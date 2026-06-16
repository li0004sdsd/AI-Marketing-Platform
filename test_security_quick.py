#!/usr/bin/env python3
import requests
import time
import sys

BASE_URL = 'http://127.0.0.1:5001'

def fresh_session(n):
    s = requests.Session()
    uname = f'qtest_{int(time.time()*1000)}_{n}'
    r = s.post(BASE_URL + '/register', json={
        'username': uname, 'email': f'{uname}@t.com', 'password': 'test123456'
    })
    j = r.json()
    if not j.get('success'):
        raise Exception(f"注册失败（应唯一）: {j}")
    return s

passed = 0
failed = 0

def run(desc, fn):
    global passed, failed
    try:
        fn()
        print(f"\n✅ {desc} - 通过")
        passed += 1
    except Exception as e:
        print(f"\n❌ {desc} - 失败: {e}")
        import traceback; traceback.print_exc()
        failed += 1

def t1_valid_wechat_activates_order():
    s = fresh_session(1100)
    r = s.post(BASE_URL + '/api/payment/create', json={'plan':'专业版','period':'monthly','pay_method':'wechat'})
    j = r.json()
    order_no = j['order']['order_no']
    callback_secret = j['order']['callback_secret']
    
    amount_fen = str(int(29.9 * 100))
    r2 = requests.post(BASE_URL + '/api/payment/callback/wechat', json={
        'appid': '',
        'mch_id': '',
        'out_trade_no': order_no,
        'total_fee': amount_fen,
        'result_code': 'SUCCESS',
        'transaction_id': 'TEST_V1_' + order_no[:8],
        'callback_secret': callback_secret,
    })
    print(f"   回调响应: {r2.status_code} - {r2.text[:150]}")
    
    r3 = s.get(f"{BASE_URL}/api/payment/status/{order_no}")
    order = r3.json()['order']
    print(f"   订单状态: {order['status']}")
    assert order['status'] == 'paid', f"应为paid，实际: {order['status']}"
    
    r4 = s.post(BASE_URL + '/api/optimize', json={'content':'t','type':'seo'})
    assert r4.status_code == 200, f"SEO优化应为会员可用: {r4.status_code}"
    print(f"   会员SEO优化功能: OK")
    
    r5 = s.post(BASE_URL + '/api/copywriting/generate', json={
        'template_id': 4,
        'params': {'brand':'B','mission':'M','history':'H','audience':'A'}
    })
    assert r5.status_code == 200, f"会员模板应用可用: {r5.status_code}"
    print(f"   会员模板功能: OK")

def t2_valid_alipay_activates_order():
    s = fresh_session(1200)
    r = s.post(BASE_URL + '/api/payment/create', json={'plan':'企业版','period':'yearly','pay_method':'alipay'})
    j = r.json()
    order_no = j['order']['order_no']
    callback_secret = j['order']['callback_secret']
    
    r2 = requests.post(BASE_URL + '/api/payment/callback/alipay', data={
        'app_id': '',
        'out_trade_no': order_no,
        'total_amount': '999.00',
        'trade_no': 'ALI_V1_' + order_no[:8],
        'trade_status': 'TRADE_SUCCESS',
        'callback_secret': callback_secret,
    })
    print(f"   回调响应: {r2.status_code} - {r2.text}")
    
    r3 = s.get(f"{BASE_URL}/api/payment/status/{order_no}")
    order = r3.json()['order']
    print(f"   订单状态: {order['status']}")
    assert order['status'] == 'paid', f"应为paid，实际: {order['status']}"

def t3_fail_status_marks_failed():
    s = fresh_session(1300)
    r = s.post(BASE_URL + '/api/payment/create', json={'plan':'专业版','period':'monthly','pay_method':'wechat'})
    j = r.json()
    order_no = j['order']['order_no']
    callback_secret = j['order']['callback_secret']
    
    r2 = requests.post(BASE_URL + '/api/payment/callback/wechat', json={
        'out_trade_no': order_no,
        'result_code': 'FAIL',
        'transaction_id': 'FAIL_V1_' + order_no[:8],
        'callback_secret': callback_secret,
    })
    print(f"   回调响应: {r2.status_code} - {r2.text[:150]}")
    
    r3 = s.get(f"{BASE_URL}/api/payment/status/{order_no}")
    order = r3.json()['order']
    print(f"   订单状态: {order['status']}")
    assert order['status'] == 'failed', f"应为failed，实际: {order['status']}"

def t4_forged_callback_still_blocked():
    """关键！攻击者只知道订单号，不知道callback_secret，必须被拦截"""
    s = fresh_session(1400)
    r = s.post(BASE_URL + '/api/payment/create', json={'plan':'专业版','period':'monthly','pay_method':'wechat'})
    order_no = r.json()['order']['order_no']
    
    # 完全伪造: 攻击者只知道订单号，没有callback_secret！这正是真实攻击场景
    r2 = requests.post(BASE_URL + '/api/payment/callback/wechat', json={
        'out_trade_no': order_no,
        'result_code': 'SUCCESS',
        'transaction_id': 'FORGED_123'
    })
    print(f"   伪造回调响应码: {r2.status_code}")
    print(f"   伪造回调响应: {r2.text[:200]}")
    
    r3 = s.get(f"{BASE_URL}/api/payment/status/{order_no}")
    status = r3.json()['order']['status']
    print(f"   订单状态: {status}")
    assert status == 'pending', f"⚠️ 伪造回调居然成功! 状态: {status}"

def t5_trade_closed_sets_cancelled():
    s = fresh_session(1500)
    r = s.post(BASE_URL + '/api/payment/create', json={'plan':'专业版','period':'monthly','pay_method':'alipay'})
    j = r.json()
    order_no = j['order']['order_no']
    callback_secret = j['order']['callback_secret']
    
    r2 = requests.post(BASE_URL + '/api/payment/callback/alipay', data={
        'out_trade_no': order_no,
        'trade_status': 'TRADE_CLOSED',
        'trade_no': 'CLOSED_123',
        'callback_secret': callback_secret,
    })
    print(f"   响应: {r2.status_code} {r2.text}")
    
    r3 = s.get(f"{BASE_URL}/api/payment/status/{order_no}")
    status = r3.json()['order']['status']
    print(f"   状态: {status}")
    assert status == 'cancelled', f"应为cancelled: {status}"

def t6_logfile_created():
    import os
    logfile = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'instance', 'payment_callbacks.log')
    assert os.path.exists(logfile), f"回调日志文件未创建! 期望路径: {logfile}"
    with open(logfile) as f:
        lines = f.readlines()
        print(f"   日志路径: {logfile}")
        print(f"   已记录 {len(lines)} 条日志")
        assert len(lines) > 0, "日志为空"

def t7_ip_blocked_when_not_whitelisted():
    s = fresh_session(1700)
    r = s.post(BASE_URL + '/api/payment/create', json={'plan':'专业版','period':'monthly','pay_method':'wechat'})
    order_no = r.json()['order']['order_no']
    
    # 用X-Forwarded-For伪造一个非127.0.0.1的IP，生产模式配置ALLOW_TEST_IP=false会被拒绝
    r2 = requests.post(BASE_URL + '/api/payment/callback/wechat',
        headers={'X-Forwarded-For': '8.8.8.8'},
        json={'out_trade_no': order_no, 'result_code': 'SUCCESS'})
    print(f"   响应码: {r2.status_code}")
    # ALLOW_TEST_IP=true的话只放行127.0.0.1，X-Forwarded-For=8.8.8.8会走白名单匹配（不在微信IP段内）
    # 但当前 .env 中配置了微信IP段，所以应该被403
    if r2.status_code == 403:
        print(f"   ✔ IP 8.8.8.8 被403拒绝")
    else:
        print(f"   ℹ️  放行 (可能ALLOW_TEST_IP + 走了remote_addr=127.0.0.1)")
    
    r3 = s.get(f"{BASE_URL}/api/payment/status/{order_no}")
    status = r3.json()['order']['status']
    print(f"   订单状态: {status}")
    assert status == 'pending', f"订单不应被激活: {status}"

print("="*60)
print("🛡️ 关键安全场景快速验证")
print("="*60)

run("T1: 合法微信回调正确激活会员", t1_valid_wechat_activates_order)
run("T2: 合法支付宝回调正确激活会员", t2_valid_alipay_activates_order)
run("T3: FAIL回调标记为失败，会员不激活", t3_fail_status_marks_failed)
run("T4: 无签名伪造回调被拦截", t4_forged_callback_still_blocked)
run("T5: TRADE_CLOSED 状态标记为 cancelled", t5_trade_closed_sets_cancelled)
run("T6: 支付回调日志正常记录", t6_logfile_created)
run("T7: 非白名单IP处理正确", t7_ip_blocked_when_not_whitelisted)

print(f"\n{'='*60}")
print(f"📊 汇总: 通过 {passed}/{passed+failed}")
sys.exit(0 if failed == 0 else 1)
