import os
from datetime import datetime, timedelta
from dotenv import load_dotenv
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
import requests
import json

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///marketing_ai.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

DEEPSEEK_API_KEY = os.getenv('DEEPSEEK_API_KEY')
DEEPSEEK_API_URL = os.getenv('DEEPSEEK_API_URL', 'https://api.deepseek.com/v1/chat/completions')

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    membership_tier = db.Column(db.String(20), default='free')
    membership_expiry = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    chat_sessions = db.relationship('ChatSession', backref='user', lazy=True, cascade='all, delete-orphan')
    copies = db.relationship('Copywriting', backref='user', lazy=True, cascade='all, delete-orphan')
    optimized_copies = db.relationship('OptimizedCopy', backref='user', lazy=True, cascade='all, delete-orphan')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def is_premium(self):
        if self.membership_tier == 'free':
            return False
        if self.membership_expiry and self.membership_expiry > datetime.utcnow():
            return True
        return False

class ChatSession(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    title = db.Column(db.String(200), default='新对话')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    messages = db.relationship('ChatMessage', backref='session', lazy=True, cascade='all, delete-orphan', order_by='ChatMessage.created_at')

class ChatMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey('chat_session.id'), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Copywriting(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    title = db.Column(db.String(200))
    content = db.Column(db.Text, nullable=False)
    copy_type = db.Column(db.String(50))
    template_id = db.Column(db.Integer, db.ForeignKey('template.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class OptimizedCopy(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    original_content = db.Column(db.Text, nullable=False)
    optimized_content = db.Column(db.Text, nullable=False)
    optimization_type = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Template(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    category = db.Column(db.String(50))
    prompt_template = db.Column(db.Text, nullable=False)
    is_premium = db.Column(db.Boolean, default=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    copies = db.relationship('Copywriting', backref='template', lazy=True)

class MembershipPlan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text)
    price_monthly = db.Column(db.Float, nullable=False)
    price_yearly = db.Column(db.Float, nullable=False)
    features = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def call_deepseek_api(messages, model="deepseek-chat", temperature=0.7, max_tokens=2000):
    headers = {
        'Content-Type': 'application/json',
        'Authorization': f'Bearer {DEEPSEEK_API_KEY}'
    }
    data = {
        'model': model,
        'messages': messages,
        'temperature': temperature,
        'max_tokens': max_tokens
    }
    try:
        response = requests.post(DEEPSEEK_API_URL, headers=headers, json=data, timeout=60)
        response.raise_for_status()
        result = response.json()
        return result['choices'][0]['message']['content']
    except Exception as e:
        return f"API调用出错: {str(e)}"

def init_db():
    with app.app_context():
        db.create_all()
        
        if not User.query.filter_by(username='admin').first():
            admin = User(username='admin', email='admin@example.com', is_admin=True)
            admin.set_password('admin123')
            db.session.add(admin)
        
        if Template.query.count() == 0:
            templates = [
                Template(name='产品推广文案', description='适用于产品发布和推广的营销文案', 
                        category='产品营销', is_premium=False,
                        prompt_template='请为以下产品写一篇有吸引力的营销文案：\n产品名称：{product_name}\n产品特点：{features}\n目标受众：{target_audience}\n文案风格：{style}'),
                Template(name='社交媒体文案', description='适用于微信、微博等社交媒体平台', 
                        category='社交媒体', is_premium=False,
                        prompt_template='请为社交媒体写一篇吸引人的文案：\n主题：{topic}\n平台：{platform}\n目标：{goal}\n风格：{style}'),
                Template(name='邮件营销文案', description='适用于电子邮件营销活动', 
                        category='邮件营销', is_premium=False,
                        prompt_template='请写一封有效的营销邮件：\n邮件主题：{subject}\n产品/服务：{product}\n目标客户：{audience}\n呼吁行动：{cta}'),
                Template(name='品牌故事', description='打造有温度的品牌故事文案', 
                        category='品牌建设', is_premium=True,
                        prompt_template='请为品牌创作一个动人的故事：\n品牌名称：{brand}\n品牌理念：{mission}\n发展历程：{history}\n目标受众：{audience}'),
                Template(name='直播带货脚本', description='直播间产品介绍和销售脚本', 
                        category='直播电商', is_premium=True,
                        prompt_template='请撰写直播带货脚本：\n产品名称：{product}\n产品价格：{price}\n核心卖点：{selling_points}\n优惠活动：{promotion}'),
                Template(name='小红书风格文案', description='适合小红书平台的种草文案', 
                        category='社交媒体', is_premium=True,
                        prompt_template='请写一篇小红书风格的种草文案：\n产品/体验：{content}\n适用人群：{audience}\n核心亮点：{highlights}\n推荐指数：{rating}'),
            ]
            db.session.add_all(templates)
        
        if MembershipPlan.query.count() == 0:
            plans = [
                MembershipPlan(name='免费版', description='基础功能，适合个人体验', 
                              price_monthly=0, price_yearly=0,
                              features='每日5次文案生成,基础模板,历史记录7天'),
                MembershipPlan(name='专业版', description='专业功能，适合营销从业者', 
                              price_monthly=29.9, price_yearly=299,
                              features='无限文案生成,全部模板,历史记录永久,文案优化,优先客服'),
                MembershipPlan(name='企业版', description='团队协作，适合企业使用', 
                              price_monthly=99.9, price_yearly=999,
                              features='所有专业版功能,多账号管理,API接入,定制模板,专属客服'),
            ]
            db.session.add_all(plans)
        
        db.session.commit()

@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        data = request.get_json() if request.is_json else request.form
        username = data.get('username')
        password = data.get('password')
        
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            if request.is_json:
                return jsonify({'success': True, 'redirect': url_for('dashboard')})
            return redirect(url_for('dashboard'))
        else:
            if request.is_json:
                return jsonify({'success': False, 'message': '用户名或密码错误'})
            flash('用户名或密码错误')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        data = request.get_json() if request.is_json else request.form
        username = data.get('username')
        email = data.get('email')
        password = data.get('password')
        
        if User.query.filter_by(username=username).first():
            if request.is_json:
                return jsonify({'success': False, 'message': '用户名已存在'})
            flash('用户名已存在')
            return redirect(url_for('register'))
        
        if User.query.filter_by(email=email).first():
            if request.is_json:
                return jsonify({'success': False, 'message': '邮箱已被注册'})
            flash('邮箱已被注册')
            return redirect(url_for('register'))
        
        user = User(username=username, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        
        login_user(user)
        if request.is_json:
            return jsonify({'success': True, 'redirect': url_for('dashboard')})
        return redirect(url_for('dashboard'))
    
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    user_copies_count = Copywriting.query.filter_by(user_id=current_user.id).count()
    chat_sessions_count = ChatSession.query.filter_by(user_id=current_user.id).count()
    templates_count = Template.query.filter_by(is_active=True).count()
    
    recent_copies = Copywriting.query.filter_by(user_id=current_user.id).order_by(Copywriting.created_at.desc()).limit(5).all()
    
    return render_template('dashboard.html', 
                         user_copies_count=user_copies_count,
                         chat_sessions_count=chat_sessions_count,
                         templates_count=templates_count,
                         recent_copies=recent_copies)

@app.route('/chat')
@login_required
def chat():
    sessions = ChatSession.query.filter_by(user_id=current_user.id).order_by(ChatSession.created_at.desc()).all()
    return render_template('chat.html', sessions=sessions)

@app.route('/api/chat/sessions', methods=['POST'])
@login_required
def create_chat_session():
    data = request.get_json()
    title = data.get('title', '新对话')
    session = ChatSession(user_id=current_user.id, title=title)
    db.session.add(session)
    db.session.commit()
    return jsonify({'success': True, 'session_id': session.id, 'title': session.title})

@app.route('/api/chat/sessions/<int:session_id>', methods=['DELETE'])
@login_required
def delete_chat_session(session_id):
    session = ChatSession.query.get_or_404(session_id)
    if session.user_id != current_user.id:
        return jsonify({'success': False, 'message': '无权限'}), 403
    db.session.delete(session)
    db.session.commit()
    return jsonify({'success': True})

@app.route('/api/chat/sessions/<int:session_id>/messages', methods=['GET'])
@login_required
def get_chat_messages(session_id):
    session = ChatSession.query.get_or_404(session_id)
    if session.user_id != current_user.id:
        return jsonify({'success': False, 'message': '无权限'}), 403
    
    messages = [{'role': msg.role, 'content': msg.content} for msg in session.messages]
    return jsonify({'success': True, 'messages': messages, 'title': session.title})

@app.route('/api/chat/send', methods=['POST'])
@login_required
def send_chat_message():
    data = request.get_json()
    session_id = data.get('session_id')
    message = data.get('message', '')
    
    if not session_id:
        session = ChatSession(user_id=current_user.id, title=message[:20] if message else '新对话')
        db.session.add(session)
        db.session.commit()
        session_id = session.id
    else:
        session = ChatSession.query.get_or_404(session_id)
        if session.user_id != current_user.id:
            return jsonify({'success': False, 'message': '无权限'}), 403
    
    user_msg = ChatMessage(session_id=session_id, role='user', content=message)
    db.session.add(user_msg)
    
    messages_history = [{'role': msg.role, 'content': msg.content} for msg in session.messages]
    messages_history.append({'role': 'user', 'content': message})
    
    system_prompt = '你是一个专业的AI营销助手，擅长营销文案写作、营销策略分析、品牌建设等。请用专业、有创意的方式回答用户的问题。'
    messages_for_api = [{'role': 'system', 'content': system_prompt}] + messages_history
    
    ai_response = call_deepseek_api(messages_for_api)
    
    ai_msg = ChatMessage(session_id=session_id, role='assistant', content=ai_response)
    db.session.add(ai_msg)
    db.session.commit()
    
    return jsonify({'success': True, 'response': ai_response, 'session_id': session_id})

@app.route('/copywriting')
@login_required
def copywriting():
    templates = Template.query.filter_by(is_active=True).all()
    categories = list(set(t.category for t in templates))
    return render_template('copywriting.html', templates=templates, categories=categories)

@app.route('/api/copywriting/generate', methods=['POST'])
@login_required
def generate_copy():
    data = request.get_json()
    template_id = data.get('template_id')
    template = Template.query.get(template_id) if template_id else None
    
    if template and template.is_premium and not current_user.is_premium():
        return jsonify({'success': False, 'message': '此模板需要会员权限'}), 403
    
    params = data.get('params', {})
    
    if template:
        prompt = template.prompt_template
        for key, value in params.items():
            placeholder = '{' + key + '}'
            prompt = prompt.replace(placeholder, str(value))
        title = f"{template.name} - {list(params.values())[0] if params else '新文案'}"
        copy_type = template.category
    else:
        prompt = data.get('prompt', '')
        title = data.get('title', '自定义文案')
        copy_type = '自定义'
    
    system_prompt = '你是一个专业的营销文案专家，请根据用户的需求，创作高质量、有吸引力的营销文案。'
    messages = [
        {'role': 'system', 'content': system_prompt},
        {'role': 'user', 'content': prompt}
    ]
    
    generated_content = call_deepseek_api(messages, temperature=0.8, max_tokens=3000)
    
    copy = Copywriting(
        user_id=current_user.id,
        title=title,
        content=generated_content,
        copy_type=copy_type,
        template_id=template_id if template else None
    )
    db.session.add(copy)
    db.session.commit()
    
    return jsonify({'success': True, 'content': generated_content, 'copy_id': copy.id})

@app.route('/templates')
@login_required
def templates():
    all_templates = Template.query.filter_by(is_active=True).all()
    categories = list(set(t.category for t in all_templates))
    return render_template('templates.html', templates=all_templates, categories=categories)

@app.route('/history')
@login_required
def history():
    copies = Copywriting.query.filter_by(user_id=current_user.id).order_by(Copywriting.created_at.desc()).all()
    chat_sessions = ChatSession.query.filter_by(user_id=current_user.id).order_by(ChatSession.created_at.desc()).all()
    optimized = OptimizedCopy.query.filter_by(user_id=current_user.id).order_by(OptimizedCopy.created_at.desc()).all()
    
    copies_dict = [{'id': c.id, 'title': c.title, 'content': c.content, 
                    'copy_type': c.copy_type, 'created_at': c.created_at.strftime('%Y-%m-%d %H:%M')} 
                   for c in copies]
    optimized_dict = [{'id': o.id, 'original_content': o.original_content, 
                       'optimized_content': o.optimized_content, 'optimization_type': o.optimization_type,
                       'created_at': o.created_at.strftime('%Y-%m-%d %H:%M')} 
                      for o in optimized]
    
    return render_template('history.html', copies=copies, copies_json=copies_dict,
                         chat_sessions=chat_sessions, optimized=optimized, optimized_json=optimized_dict)

@app.route('/api/history/copy/<int:copy_id>', methods=['DELETE'])
@login_required
def delete_copy(copy_id):
    copy = Copywriting.query.get_or_404(copy_id)
    if copy.user_id != current_user.id and not current_user.is_admin:
        return jsonify({'success': False, 'message': '无权限'}), 403
    db.session.delete(copy)
    db.session.commit()
    return jsonify({'success': True})

@app.route('/optimize')
@login_required
def optimize():
    return render_template('optimize.html')

@app.route('/api/optimize', methods=['POST'])
@login_required
def optimize_copy():
    data = request.get_json()
    original_content = data.get('content', '')
    optimization_type = data.get('type', 'general')
    
    if not current_user.is_premium() and optimization_type != 'general':
        return jsonify({'success': False, 'message': '高级优化需要会员权限'}), 403
    
    optimization_prompts = {
        'general': '请优化以下文案，使其更有吸引力和说服力：\n',
        'seo': '请优化以下文案，使其更符合SEO优化，提高搜索引擎排名：\n',
        'emotional': '请为以下文案添加更多情感元素，使其更具感染力：\n',
        'concise': '请精简以下文案，使其更简洁有力：\n',
        'humorous': '请为以下文案添加幽默感，使其更有趣味性：\n'
    }
    
    prompt = optimization_prompts.get(optimization_type, optimization_prompts['general']) + original_content
    
    system_prompt = '你是一个专业的文案优化专家，请根据用户的需求对文案进行优化。'
    messages = [
        {'role': 'system', 'content': system_prompt},
        {'role': 'user', 'content': prompt}
    ]
    
    optimized_content = call_deepseek_api(messages, temperature=0.7, max_tokens=3000)
    
    opt_copy = OptimizedCopy(
        user_id=current_user.id,
        original_content=original_content,
        optimized_content=optimized_content,
        optimization_type=optimization_type
    )
    db.session.add(opt_copy)
    db.session.commit()
    
    return jsonify({'success': True, 'optimized_content': optimized_content})

@app.route('/membership')
@login_required
def membership():
    plans = MembershipPlan.query.filter_by(is_active=True).all()
    return render_template('membership.html', plans=plans)

@app.route('/api/membership/subscribe', methods=['POST'])
@login_required
def subscribe():
    data = request.get_json()
    plan_name = data.get('plan', '专业版')
    period = data.get('period', 'monthly')
    
    plan = MembershipPlan.query.filter_by(name=plan_name, is_active=True).first()
    if not plan:
        return jsonify({'success': False, 'message': '套餐不存在'})
    
    if plan_name == '免费版':
        current_user.membership_tier = 'free'
        current_user.membership_expiry = None
    else:
        days = 30 if period == 'monthly' else 365
        current_user.membership_tier = plan_name
        current_user.membership_expiry = datetime.utcnow() + timedelta(days=days)
    
    db.session.commit()
    
    return jsonify({'success': True, 'message': f'成功订阅{plan_name}'})

@app.route('/admin')
@login_required
def admin():
    if not current_user.is_admin:
        return redirect(url_for('dashboard'))
    
    total_users = User.query.count()
    total_copies = Copywriting.query.count()
    total_templates = Template.query.count()
    premium_users = User.query.filter(User.membership_tier != 'free').count()
    
    recent_users = User.query.order_by(User.created_at.desc()).limit(10).all()
    recent_copies = Copywriting.query.order_by(Copywriting.created_at.desc()).limit(10).all()
    
    return render_template('admin.html',
                         total_users=total_users,
                         total_copies=total_copies,
                         total_templates=total_templates,
                         premium_users=premium_users,
                         recent_users=recent_users,
                         recent_copies=recent_copies)

@app.route('/admin/templates', methods=['GET', 'POST'])
@login_required
def admin_templates():
    if not current_user.is_admin:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        data = request.get_json() if request.is_json else request.form
        action = data.get('action')
        
        if action == 'create':
            template = Template(
                name=data.get('name'),
                description=data.get('description'),
                category=data.get('category'),
                prompt_template=data.get('prompt_template'),
                is_premium=data.get('is_premium') == 'on' or data.get('is_premium') == True,
                is_active=True
            )
            db.session.add(template)
            db.session.commit()
            return jsonify({'success': True}) if request.is_json else redirect(url_for('admin_templates'))
        
        elif action == 'delete':
            template_id = data.get('id')
            template = Template.query.get(template_id)
            if template:
                template.is_active = False
                db.session.commit()
            return jsonify({'success': True}) if request.is_json else redirect(url_for('admin_templates'))
    
    templates = Template.query.all()
    return render_template('admin_templates.html', templates=templates)

@app.route('/admin/users')
@login_required
def admin_users():
    if not current_user.is_admin:
        return redirect(url_for('dashboard'))
    users = User.query.all()
    return render_template('admin_users.html', users=users)

@app.route('/api/admin/user/<int:user_id>', methods=['POST'])
@login_required
def admin_update_user(user_id):
    if not current_user.is_admin:
        return jsonify({'success': False, 'message': '无权限'}), 403
    
    user = User.query.get_or_404(user_id)
    data = request.get_json()
    
    if 'username' in data:
        user.username = data['username']
    if 'email' in data:
        user.email = data['email']
    if 'membership_tier' in data:
        user.membership_tier = data['membership_tier']
    if 'is_admin' in data:
        user.is_admin = data['is_admin']
    
    db.session.commit()
    return jsonify({'success': True})

if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5001)
