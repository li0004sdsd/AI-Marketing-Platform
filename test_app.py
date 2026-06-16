#!/usr/bin/env python3
import requests
import json
import sys

BASE_URL = 'http://127.0.0.1:5001'

def run_test(desc, func):
    print(f"\n{'='*60}")
    print(f"测试: {desc}")
    print(f"{'='*60}")
    try:
        result = func()
        print(f"✅ {desc} - 测试通过")
        return result
    except Exception as e:
        print(f"❌ {desc} - 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return None

session = requests.Session()

def test_1_homepage():
    r = session.get(BASE_URL + '/')
    assert r.status_code == 200 or r.status_code == 302
    return True

def test_2_login_page():
    r = session.get(BASE_URL + '/login')
    assert r.status_code == 200
    assert 'AI营销助手' in r.text
    return True

def test_3_register_page():
    r = session.get(BASE_URL + '/register')
    assert r.status_code == 200
    assert '加入我们' in r.text
    return True

def test_4_register_user():
    data = {
        'username': 'testuser',
        'email': 'test@example.com',
        'password': 'test123456'
    }
    r = session.post(BASE_URL + '/register', json=data)
    result = r.json()
    if not result.get('success'):
        if '已存在' in result.get('message', '') or 'exist' in result.get('message', ''):
            print("   用户已存在，跳过注册")
            return True
        raise Exception(result.get('message', '注册失败'))
    return True

def test_5_login():
    data = {
        'username': 'testuser',
        'password': 'test123456'
    }
    r = session.post(BASE_URL + '/login', json=data)
    result = r.json()
    assert result.get('success') == True
    return True

def test_6_dashboard():
    r = session.get(BASE_URL + '/dashboard')
    assert r.status_code == 200
    assert '欢迎回来' in r.text or '控制台' in r.text
    return True

def test_7_chat_page():
    r = session.get(BASE_URL + '/chat')
    assert r.status_code == 200
    assert 'AI营销助手' in r.text
    return True

def test_8_copywriting_page():
    r = session.get(BASE_URL + '/copywriting')
    assert r.status_code == 200
    assert '文案生成' in r.text
    return True

def test_9_templates_page():
    r = session.get(BASE_URL + '/templates')
    assert r.status_code == 200
    assert '模板中心' in r.text
    return True

def test_10_history_page():
    r = session.get(BASE_URL + '/history')
    assert r.status_code == 200
    assert '历史记录' in r.text
    return True

def test_11_optimize_page():
    r = session.get(BASE_URL + '/optimize')
    assert r.status_code == 200
    assert '文案优化' in r.text
    return True

def test_12_membership_page():
    r = session.get(BASE_URL + '/membership')
    assert r.status_code == 200
    assert '会员订阅' in r.text
    return True

def test_13_deepseek_api():
    data = {
        'template_id': None,
        'prompt': '写一句简短的产品介绍文案，产品是一款智能手环',
        'title': '测试文案'
    }
    r = session.post(BASE_URL + '/api/copywriting/generate', json=data)
    result = r.json()
    assert result.get('success') == True
    assert 'content' in result
    assert len(result['content']) > 0
    print(f"   生成的文案长度: {len(result['content'])} 字")
    preview = result['content'][:100].replace('\n', ' ')
    print(f"   文案预览: {preview}...")
    return True

def test_14_chat_api():
    data = {
        'session_id': None,
        'message': '你好，请简单介绍一下你自己'
    }
    r = session.post(BASE_URL + '/api/chat/send', json=data)
    result = r.json()
    assert result.get('success') == True
    assert 'response' in result
    assert len(result['response']) > 0
    print(f"   AI回复长度: {len(result['response'])} 字")
    preview = result['response'][:100].replace('\n', ' ')
    print(f"   回复预览: {preview}...")
    return result.get('session_id')

def test_15_optimize_api():
    data = {
        'content': '我们的产品很好用，价格也便宜。',
        'type': 'general'
    }
    r = session.post(BASE_URL + '/api/optimize', json=data)
    result = r.json()
    assert result.get('success') == True
    assert 'optimized_content' in result
    assert len(result['optimized_content']) > 0
    print(f"   优化后长度: {len(result['optimized_content'])} 字")
    return True

def test_16_subscribe():
    data = {
        'plan': '专业版',
        'period': 'monthly'
    }
    r = session.post(BASE_URL + '/api/membership/subscribe', json=data)
    result = r.json()
    assert result.get('success') == True
    return True

def test_17_admin_login():
    admin_session = requests.Session()
    data = {
        'username': 'admin',
        'password': 'admin123'
    }
    r = admin_session.post(BASE_URL + '/login', json=data)
    result = r.json()
    assert result.get('success') == True
    return admin_session

def test_18_admin_page(admin_session):
    r = admin_session.get(BASE_URL + '/admin')
    assert r.status_code == 200
    assert '管理后台' in r.text or '数据概览' in r.text
    return True

def test_19_admin_templates(admin_session):
    r = admin_session.get(BASE_URL + '/admin/templates')
    assert r.status_code == 200
    assert '模板管理' in r.text
    return True

def test_20_admin_users(admin_session):
    r = admin_session.get(BASE_URL + '/admin/users')
    assert r.status_code == 200
    assert '用户管理' in r.text
    return True

def test_21_logout():
    r = session.get(BASE_URL + '/logout')
    assert r.status_code == 200 or r.status_code == 302
    return True

def main():
    print("🚀 AI营销文案平台 - 功能测试")
    print(f"测试地址: {BASE_URL}")
    
    passed = 0
    failed = 0
    
    if run_test("首页访问", test_1_homepage): passed += 1
    else: failed += 1
    
    if run_test("登录页面", test_2_login_page): passed += 1
    else: failed += 1
    
    if run_test("注册页面", test_3_register_page): passed += 1
    else: failed += 1
    
    if run_test("用户注册", test_4_register_user): passed += 1
    else: failed += 1
    
    if run_test("用户登录", test_5_login): passed += 1
    else: failed += 1
    
    if run_test("控制台页面", test_6_dashboard): passed += 1
    else: failed += 1
    
    if run_test("AI聊天页面", test_7_chat_page): passed += 1
    else: failed += 1
    
    if run_test("文案生成页面", test_8_copywriting_page): passed += 1
    else: failed += 1
    
    if run_test("模板中心页面", test_9_templates_page): passed += 1
    else: failed += 1
    
    if run_test("历史记录页面", test_10_history_page): passed += 1
    else: failed += 1
    
    if run_test("文案优化页面", test_11_optimize_page): passed += 1
    else: failed += 1
    
    if run_test("会员订阅页面", test_12_membership_page): passed += 1
    else: failed += 1
    
    print(f"\n{'='*60}")
    print("🔌 DeepSeek API 功能测试")
    print(f"{'='*60}")
    
    try:
        if run_test("文案生成API", test_13_deepseek_api): passed += 1
        else: failed += 1
    except Exception as e:
        print(f"⚠️  文案生成API测试跳过: {e}")
    
    try:
        session_id = run_test("AI聊天API", test_14_chat_api)
        if session_id: passed += 1
        else: failed += 1
    except Exception as e:
        print(f"⚠️  AI聊天API测试跳过: {e}")
    
    try:
        if run_test("文案优化API", test_15_optimize_api): passed += 1
        else: failed += 1
    except Exception as e:
        print(f"⚠️  文案优化API测试跳过: {e}")
    
    if run_test("会员订阅", test_16_subscribe): passed += 1
    else: failed += 1
    
    print(f"\n{'='*60}")
    print("🎛️ 管理后台测试")
    print(f"{'='*60}")
    
    admin_session = run_test("管理员登录", test_17_admin_login)
    if admin_session:
        passed += 1
        if run_test("管理后台首页", lambda: test_18_admin_page(admin_session)): passed += 1
        else: failed += 1
        
        if run_test("模板管理", lambda: test_19_admin_templates(admin_session)): passed += 1
        else: failed += 1
        
        if run_test("用户管理", lambda: test_20_admin_users(admin_session)): passed += 1
        else: failed += 1
    else:
        failed += 1
        print("⚠️  管理后台测试跳过（管理员登录失败）")
    
    if run_test("退出登录", test_21_logout): passed += 1
    else: failed += 1
    
    print(f"\n{'='*60}")
    print("📊 测试结果汇总")
    print(f"{'='*60}")
    print(f"总测试项: {passed + failed}")
    print(f"✅ 通过: {passed}")
    print(f"❌ 失败: {failed}")
    print(f"通过率: {passed/(passed+failed)*100:.1f}%")
    
    if failed == 0:
        print("\n🎉 所有测试通过！平台运行正常！")
        return 0
    else:
        print(f"\n⚠️  有 {failed} 项测试失败，请检查相关功能")
        return 1

if __name__ == '__main__':
    sys.exit(main())
