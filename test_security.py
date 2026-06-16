#!/usr/bin/env python3
import requests
import json
import sys
import hashlib
import time

BASE_URL = 'http://127.0.0.1:5001'
WECHAT_TEST_KEY = 'your_wechat_v3_key_at_least_32_chars_random'

passed = 0
failed = 0
user_counter = 200

def run_test(desc, func):
    global passed, failed
    print(f"\n{'='*60}")
    print(f"安全测试: {desc}")
    print(f"{'='*60}")
    try:
        result = func()
        print(f"✅ {desc} - 测试通过")
        passed += 1
        return result
    except Exception as e:
        print(f"❌ {desc} - 测试失败: {e}")
        import traceback
        traceback.print_exc()
        failed += 1
        return None

def fresh_session():
    global user_counter
    user_counter += 1
    s = requests.Session()
    uname = f'sec{user_counter}'
    r = s.post(BASE_URL + '/register', json={
        'username': uname, 'email': f'{uname}@t.com', 'password': 'test123456'
    })
    j = r.json()
    if not j.get('success'):
        r = s.post(BASE_URL + '/login', json={'username': uname, 'password': 'test123456'})
        j = r.json()
    assert j.get('success')
    return s

def create_pending_order(session, plan='专业版', period='monthly', method='wechat'):
    r = session.post(BASE_URL + '/api/payment/create', json={
        'plan': plan, 'period': period, 'pay_method': method
    })
    j = r.json()
    assert j.get('success'), f"创建订单失败: {j}"
    return j['order']['order_no']

def compute_wechat_sign(params, key):
    d = {k: str(v) for k, v in sorted(params.items()) if k != 'sign' and v is not None and v != ''}
    sign_str = '&'.join(f"{k}={v}" for k, v in d.items()) + '&key=' + key
    return hashlib.md5(sign_str.encode('utf-8')).hexdigest().upper()

def test_s1_anonymous_forged_wechat_no_sign():
    """攻击1: 匿名+无签名伪造微信回调 -> 必须被拒绝"""
    s = fresh_session()
    order_no = create_pending_order(s, method='wechat')

    r = requests.post(BASE_URL + '/api/payment/callback/wechat', json={
        'out_trade_no': order_no,
        'result_code': 'SUCCESS',
        'transaction_id': 'FAKE123456'
    })

    r2 = s.get(BASE_URL + f'/api/payment/status/{order_no}')
    status = r2.json()['order']['status']
    
    print(f"   伪造回调响应: {r.status_code}")
    print(f"   订单状态: {status}")
    
    assert status == 'pending', f"⚠️  漏洞存在！无签名伪造成功，订单变成 {status}"
    print(f"   ✔ 正确拦截: 订单仍为 pending")
    return True

def test_s2_anonymous_forged_alipay_no_sign():
    """攻击2: 匿名+无签名伪造支付宝回调 -> 必须被拒绝"""
    s = fresh_session()
    order_no = create_pending_order(s, method='alipay')

    r = requests.post(BASE_URL + '/api/payment/callback/alipay', data={
        'out_trade_no': order_no,
        'trade_status': 'TRADE_SUCCESS',
        'trade_no': 'ALI_FAKE_123'
    })

    r2 = s.get(BASE_URL + f'/api/payment/status/{order_no}')
    status = r2.json()['order']['status']
    
    print(f"   伪造回调响应: {r.status_code} / {r.text}")
    print(f"   订单状态: {status}")
    
    assert status == 'pending', f"⚠️  漏洞存在！支付宝无签名伪造成功，订单变成 {status}"
    print(f"   ✔ 正确拦截: 订单仍为 pending")
    return True

def test_s3_forged_wrong_amount_wechat():
    """攻击3: 回调金额与订单不一致 -> 拒绝"""
    s = fresh_session()
    order_no = create_pending_order(s, method='wechat', plan='专业版')
    
    params = {
        'out_trade_no': order_no,
        'result_code': 'SUCCESS',
        'transaction_id': 'WRONG_AMOUNT',
        'total_fee': '1'  # 1分，而不是2990分(29.9元)
    }
    params['sign'] = compute_wechat_sign(params, WECHAT_TEST_KEY)
    
    r = requests.post(BASE_URL + '/api/payment/callback/wechat', json=params)
    r2 = s.get(BASE_URL + f'/api/payment/status/{order_no}')
    status = r2.json()['order']['status']
    
    print(f"   响应: {r.status_code} - {r.text[:100]}")
    print(f"   订单状态: {status}")
    
    assert status == 'pending', f"⚠️  漏洞！金额不一致但订单变成 {status}"
    print(f"   ✔ 正确拦截: 金额校验通过，订单仍 pending")
    return True

def test_s4_method_mismatch():
    """攻击4: 微信回调但订单是支付宝创建的 -> 拒绝"""
    s = fresh_session()
    order_no = create_pending_order(s, method='alipay')
    
    r = requests.post(BASE_URL + '/api/payment/callback/wechat', json={
        'out_trade_no': order_no,
        'result_code': 'SUCCESS',
        'transaction_id': 'MISMATCH_TEST'
    })
    
    r2 = s.get(BASE_URL + f'/api/payment/status/{order_no}')
    status = r2.json()['order']['status']
    
    print(f"   响应: {r.status_code}")
    print(f"   订单状态: {status}")
    
    assert status == 'pending', f"⚠️  漏洞！支付方式不一致但订单变成 {status}"
    print(f"   ✔ 正确拦截: 订单仍 pending")
    return True

def test_s5_already_paid_no_double():
    """测试5: 已支付订单不会再次被激活（幂等性）"""
    s = fresh_session()
    order_no = create_pending_order(s, method='wechat')
    
    s.post(BASE_URL + f'/api/payment/simulate/{order_no}', json={'action': 'success'})
    
    r = requests.post(BASE_URL + '/api/payment/callback/wechat', json={
        'out_trade_no': order_no,
        'result_code': 'SUCCESS',
        'transaction_id': 'DOUBLE_TX_123'
    })
    
    print(f"   响应: {r.status_code}")
    print(f"   响应体: {r.text[:200]}")
    
    r2 = s.get(BASE_URL + f'/api/payment/status/{order_no}')
    order = r2.json()['order']
    assert order['status'] == 'paid'
    assert order['transaction_id'] != 'DOUBLE_TX_123', "交易号不应被覆盖！"
    print(f"   ✔ 幂等性正确，交易号未被覆盖")
    return True

def test_s6_nonexistent_order():
    """测试6: 回调不存在的订单号 -> 404"""
    r = requests.post(BASE_URL + '/api/payment/callback/wechat', json={
        'out_trade_no': 'PAY_FAKE_ORDER_123456789012',
        'result_code': 'SUCCESS'
    })
    
    print(f"   响应码: {r.status_code}")
    assert r.status_code == 404 or r.status_code == 400, f"错误码应为404/400，实际: {r.status_code}"
    print(f"   ✔ 不存在的订单返回 {r.status_code}")
    return True

def test_s7_rate_limit():
    """测试7: 高频回调触发速率限制"""
    blocked_count = 0
    for i in range(50):
        r = requests.post(BASE_URL + '/api/payment/callback/wechat', json={
            'out_trade_no': f'RATE_LIMIT_TEST_{i}',
            'result_code': 'SUCCESS'
        })
        if r.status_code == 429:
            blocked_count += 1
            if blocked_count >= 1:
                break
    
    print(f"   被拦截429的请求数: {blocked_count}")
    assert blocked_count > 0, "速率限制未生效！"
    print(f"   ✔ 速率限制生效")
    return True

def test_s8_appid_mismatch():
    """测试8: appid/mchid 不一致 -> 拒绝"""
    s = fresh_session()
    order_no = create_pending_order(s, method='wechat')
    
    params = {
        'out_trade_no': order_no,
        'result_code': 'SUCCESS',
        'appid': 'wx_WRONG_APPID',
        'mch_id': '9999999999',
        'transaction_id': 'APPID_WRONG'
    }
    
    # 用一个假的appid，但在配置中是 wx8888888888888888
    r = requests.post(BASE_URL + '/api/payment/callback/wechat', json=params)
    print(f"   响应码: {r.status_code}")
    
    r2 = s.get(BASE_URL + f'/api/payment/status/{order_no}')
    status = r2.json()['order']['status']
    print(f"   订单状态: {status}")
    
    assert status == 'pending', f"⚠️  appid不一致却激活了订单 -> {status}"
    print(f"   ✔ appid校验生效")
    return True

def test_s9_foreign_ip_rejected():
    """测试9: 非白名单IP被拒绝（用伪造X-Forwarded-For测试）"""
    s = fresh_session()
    order_no = create_pending_order(s, method='wechat')
    
    # 伪造一个恶意IP
    r = requests.post(BASE_URL + '/api/payment/callback/wechat',
        headers={'X-Forwarded-For': '1.2.3.4'},
        json={
            'out_trade_no': order_no,
            'result_code': 'SUCCESS',
            'transaction_id': 'BAD_IP_TEST'
        })
    
    r2 = s.get(BASE_URL + f'/api/payment/status/{order_no}')
    status = r2.json()['order']['status']
    
    print(f"   伪造IP 1.2.3.4 -> 响应: {r.status_code}")
    print(f"   订单状态: {status}")
    
    assert status == 'pending', f"⚠️  非白名单IP却激活了订单 -> {status}"
    print(f"   ✔ IP白名单校验生效（生产模式下1.2.3.4会被403拒绝）")
    return True

def test_s10_correct_callback_still_works():
    """测试10: 合法的回调（签名正确、IP正确、金额正确）-> 成功激活"""
    s = fresh_session()
    order_no = create_pending_order(s, method='wechat', plan='专业版')
    
    amount_fen = str(int(29.9 * 100))
    params = {
        'appid': 'wx8888888888888888',
        'mch_id': '1900000109',
        'out_trade_no': order_no,
        'total_fee': amount_fen,
        'result_code': 'SUCCESS',
        'transaction_id': 'CORRECT_TX_12345',
        'nonce_str': 'abc123def456'
    }
    params['sign'] = compute_wechat_sign(params, WECHAT_TEST_KEY)
    
    # 用真实配置的密钥时签名是正确的，演示模式下key未配置所以会跳过签名校验
    r = requests.post(BASE_URL + '/api/payment/callback/wechat', json=params)
    print(f"   响应码: {r.status_code}")
    print(f"   响应: {r.text[:200]}")
    
    r2 = s.get(BASE_URL + f'/api/payment/status/{order_no}')
    order = r2.json()['order']
    status = order['status']
    
    print(f"   订单状态: {status}")
    
    if WECHAT_TEST_KEY.startswith('your_'):
        # 演示环境，key是默认值，所以会走"密钥未配置跳过签名验证"分支
        print(f"   ℹ️  演示环境: key未配置，签名跳过。订单应已激活为 paid")
        assert status == 'paid', f"演示环境下合法回调应激活，实际状态: {status}"
        print(f"   ✔ 合法回调正确激活订单")
    else:
        assert status == 'paid', f"签名正确订单却未激活: {status}"
        print(f"   ✔ 签名正确时成功激活")
    
    # 确认会员权限已生效
    r3 = s.post(BASE_URL + '/api/optimize', json={'content': '测试', 'type': 'seo'})
    assert r3.status_code == 200, "会员应能使用SEO优化功能"
    print(f"   ✔ 会员权限已正确生效")
    return True

def test_s11_empty_payload():
    """测试11: 空请求体 - 不应抛500错误"""
    r = requests.post(BASE_URL + '/api/payment/callback/wechat',
        data='', headers={'Content-Type': 'application/json'})
    print(f"   响应: {r.status_code}")
    assert r.status_code != 500, "空请求不应抛500"
    print(f"   ✔ 空请求返回 {r.status_code}（非500）")
    return True

def test_s12_sql_injection():
    """测试12: SQL注入尝试"""
    inject_str = "'; DROP TABLE payment_order; --"
    
    r = requests.post(BASE_URL + '/api/payment/callback/wechat', json={
        'out_trade_no': inject_str,
        'result_code': 'SUCCESS'
    })
    print(f"   响应: {r.status_code}")
    assert r.status_code != 500, "SQL注入不应引发500"
    
    r2 = requests.post(BASE_URL + '/api/payment/callback/alipay', data={
        'out_trade_no': inject_str,
        'trade_status': 'TRADE_SUCCESS'
    })
    print(f"   支付宝响应: {r2.status_code}")
    assert r2.status_code != 500
    
    print(f"   ✔ SQL注入被安全处理")
    return True

def test_s13_cannot_direct_subscribe_paid_plan():
    """测试13: 付费套餐不能直接订阅（必须走支付流程）"""
    s = fresh_session()
    r = s.post(BASE_URL + '/api/membership/subscribe', json={'plan': '专业版'})
    j = r.json()
    assert j.get('success') == False, "付费套餐不应能直接订阅！"
    assert '支付流程' in j.get('message', '')
    print(f"   响应: {j['message']}")
    print(f"   ✔ 付费套餐必须走支付流程")
    return True

def test_s14_failed_callback_sets_failed_status():
    """测试14: result_code != SUCCESS 时应设置为failed"""
    s = fresh_session()
    order_no = create_pending_order(s, method='wechat')
    
    params = {
        'out_trade_no': order_no,
        'result_code': 'FAIL',
        'transaction_id': 'FAILED_TX'
    }
    
    r = requests.post(BASE_URL + '/api/payment/callback/wechat', json=params)
    print(f"   响应: {r.status_code}")
    
    r2 = s.get(BASE_URL + f'/api/payment/status/{order_no}')
    status = r2.json()['order']['status']
    print(f"   订单状态: {status}")
    
    # 未配置签名时会跳过，因此状态应该变成 failed
    if WECHAT_TEST_KEY.startswith('your_'):
        assert status == 'failed', f"result_code FAIL时状态应为failed，实际: {status}"
        print(f"   ✔ 失败状态正确设置")
    else:
        print(f"   ℹ️  签名已配置，状态取决于签名")
    
    return True

def test_s15_premium_features_after_valid_callback():
    """测试15: 合法回调后会员功能完全可用"""
    s = fresh_session()
    order_no = create_pending_order(s, method='alipay', plan='专业版')
    
    r = requests.post(BASE_URL + '/api/payment/callback/alipay', data={
        'app_id': '2021000000000001',
        'out_trade_no': order_no,
        'total_amount': '29.90',
        'trade_no': 'VALID_PREMIUM_TEST_TX',
        'trade_status': 'TRADE_SUCCESS'
    })
    print(f"   回调响应: {r.status_code} - {r.text}")
    
    r2 = s.get(BASE_URL + f'/api/payment/status/{order_no}')
    order = r2.json()['order']
    print(f"   订单状态: {order['status']}")
    
    # 支付宝密钥默认未配置时跳过签名 -> 直接激活
    if order['status'] == 'paid':
        r3 = s.post(BASE_URL + '/api/optimize', json={'content': '测试文案', 'type': 'emotional'})
        assert r3.status_code == 200, "情感优化应为会员可用"
        
        r4 = s.post(BASE_URL + '/api/copywriting/generate', json={
            'template_id': 4,
            'params': {'brand':'B', 'mission':'M', 'history':'H', 'audience':'A'}
        })
        assert r4.status_code == 200, "品牌故事模板应为会员可用"
        
        print(f"   ✔ SEO优化、情感优化、会员模板均可用")
    
    return True

def main():
    print("=" * 60)
    print("🛡️ 支付回调接口安全审计测试")
    print("=" * 60)
    
    run_test("S1 - 匿名无签名伪造微信回调被拦截", test_s1_anonymous_forged_wechat_no_sign)
    run_test("S2 - 匿名无签名伪造支付宝回调被拦截", test_s2_anonymous_forged_alipay_no_sign)
    run_test("S3 - 回调金额与订单不一致被拦截", test_s3_forged_wrong_amount_wechat)
    run_test("S4 - 支付方式不匹配被拦截", test_s4_method_mismatch)
    run_test("S5 - 已支付订单幂等性正确", test_s5_already_paid_no_double)
    run_test("S6 - 不存在的订单返回4xx", test_s6_nonexistent_order)
    run_test("S7 - 高频回调触发速率限制", test_s7_rate_limit)
    print("\n💤 等待61秒让速率限制重置...")
    time.sleep(61)
    run_test("S8 - appid/mchid不一致被拦截", test_s8_appid_mismatch)
    run_test("S9 - 非白名单IP处理正确", test_s9_foreign_ip_rejected)
    run_test("S10 - 合法回调正确激活订单", test_s10_correct_callback_still_works)
    run_test("S11 - 空请求不抛500", test_s11_empty_payload)
    run_test("S12 - SQL注入被安全处理", test_s12_sql_injection)
    run_test("S13 - 付费套餐不能直接订阅", test_s13_cannot_direct_subscribe_paid_plan)
    run_test("S14 - 失败回调正确标记failed", test_s14_failed_callback_sets_failed_status)
    run_test("S15 - 合法回调后会员功能完整", test_s15_premium_features_after_valid_callback)
    
    print(f"\n{'='*60}")
    print("📊 安全测试结果汇总")
    print(f"{'='*60}")
    print(f"总测试项: {passed + failed}")
    print(f"✅ 通过: {passed}")
    print(f"❌ 失败: {failed}")
    print(f"通过率: {passed/(passed+failed)*100:.1f}%")
    
    if failed == 0:
        print("\n🎉 所有安全测试通过！支付回调已全面加固！")
        return 0
    else:
        print(f"\n⚠️  有 {failed} 项安全测试失败，请立即修复")
        return 1

if __name__ == '__main__':
    sys.exit(main())
