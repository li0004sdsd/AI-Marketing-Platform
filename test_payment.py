#!/usr/bin/env python3
import requests
import json
import sys
import time

BASE_URL = 'http://127.0.0.1:5001'

passed = 0
failed = 0
user_counter = 300 + int(time.time()) % 1000

def run_test(desc, func):
    global passed, failed
    print(f"\n{'='*60}")
    print(f"测试: {desc}")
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
    uname = f'paytest{user_counter}'
    email = f'{uname}@test.com'
    r = s.post(BASE_URL + '/register', json={
        'username': uname, 'email': email, 'password': 'test123456'
    })
    result = r.json()
    if not result.get('success'):
        if '已存在' in result.get('message', ''):
            r = s.post(BASE_URL + '/login', json={
                'username': uname, 'password': 'test123456'
            })
            result = r.json()
    assert result.get('success') == True, f"登录/注册失败: {result}"
    return s

def test_1_free_user_no_premium():
    s = fresh_session()
    r = s.get(BASE_URL + '/dashboard', allow_redirects=True)
    assert r.status_code == 200
    r = s.get(BASE_URL + '/membership', allow_redirects=True)
    assert r.status_code == 200
    assert '免费' in r.text or 'free' in r.text.lower()
    return True

def test_2_cannot_subscribe_without_payment():
    s = fresh_session()
    r = s.post(BASE_URL + '/api/membership/subscribe', json={'plan': '专业版'})
    result = r.json()
    assert result.get('success') == False
    assert '支付流程' in result.get('message', '')
    print(f"   正确拦截: {result['message']}")
    return True

def test_3_create_wechat_payment():
    s = fresh_session()
    r = s.post(BASE_URL + '/api/payment/create', json={
        'plan': '专业版', 'period': 'monthly', 'pay_method': 'wechat'
    })
    result = r.json()
    assert result.get('success') == True
    assert result['order']['status'] == 'pending'
    assert result['order']['pay_method'] == 'wechat'
    assert result['amount'] == 29.9
    assert 'PAY' in result['order']['order_no']
    print(f"   订单号: {result['order']['order_no']}")
    print(f"   金额: ¥{result['amount']}")
    return (s, result['order']['order_no'])

def test_4_create_alipay_payment():
    s = fresh_session()
    r = s.post(BASE_URL + '/api/payment/create', json={
        'plan': '企业版', 'period': 'yearly', 'pay_method': 'alipay'
    })
    result = r.json()
    assert result.get('success') == True
    assert result['order']['pay_method'] == 'alipay'
    assert result['amount'] == 999
    print(f"   订单号: {result['order']['order_no']}")
    print(f"   金额: ¥{result['amount']}")
    return True

def test_5_check_payment_status():
    s = fresh_session()
    r = s.post(BASE_URL + '/api/payment/create', json={
        'plan': '专业版', 'period': 'monthly', 'pay_method': 'wechat'
    })
    result = r.json()
    assert result.get('success') == True
    order_no = result['order']['order_no']
    
    r = s.get(BASE_URL + f'/api/payment/status/{order_no}')
    result = r.json()
    assert result.get('success') == True
    assert result['order']['status'] == 'pending'
    assert result['order']['order_no'] == order_no
    print(f"   订单状态: {result['order']['status']}")
    return True

def test_6_simulate_payment_success():
    s = fresh_session()
    r = s.post(BASE_URL + '/api/payment/create', json={
        'plan': '专业版', 'period': 'monthly', 'pay_method': 'wechat'
    })
    order_no = r.json()['order']['order_no']
    print(f"   创建订单: {order_no}")
    
    r = s.post(BASE_URL + f'/api/payment/simulate/{order_no}', json={'action': 'success'})
    result = r.json()
    assert result.get('success') == True
    assert '会员已激活' in result.get('message', '')
    print(f"   支付结果: {result['message']}")
    print(f"   交易号: {result.get('transaction_id', '')}")
    
    r = s.get(BASE_URL + f'/api/payment/status/{order_no}')
    order = r.json()['order']
    assert order['status'] == 'paid'
    assert order['transaction_id'] is not None
    print(f"   订单状态: {order['status']}")
    
    r = s.get(BASE_URL + '/membership', allow_redirects=True)
    assert r.status_code == 200
    assert '专业版' in r.text or '当前套餐' in r.text
    print(f"   会员页面确认: 专业版会员")
    
    return True

def test_7_simulate_payment_failure():
    s = fresh_session()
    r = s.post(BASE_URL + '/api/payment/create', json={
        'plan': '专业版', 'period': 'monthly', 'pay_method': 'alipay'
    })
    order_no = r.json()['order']['order_no']
    print(f"   创建订单: {order_no}")
    
    r = s.post(BASE_URL + f'/api/payment/simulate/{order_no}', json={'action': 'fail'})
    result = r.json()
    assert result.get('success') == False
    assert '失败' in result.get('message', '')
    print(f"   支付结果: {result['message']}")
    
    r = s.get(BASE_URL + f'/api/payment/status/{order_no}')
    order = r.json()['order']
    assert order['status'] == 'failed'
    print(f"   订单状态: {order['status']}")
    
    r = s.get(BASE_URL + '/api/payment/orders')
    orders = r.json()['orders']
    paid_orders = [o for o in orders if o['status'] == 'paid']
    assert len(paid_orders) == 0
    print(f"   确认: 无已支付订单，会员未激活")
    
    return True

def test_8_cancel_order():
    s = fresh_session()
    r = s.post(BASE_URL + '/api/payment/create', json={
        'plan': '企业版', 'period': 'monthly', 'pay_method': 'wechat'
    })
    order_no = r.json()['order']['order_no']
    
    r = s.post(BASE_URL + f'/api/payment/simulate/{order_no}', json={'action': 'cancel'})
    result = r.json()
    assert result.get('success') == True
    
    r = s.get(BASE_URL + f'/api/payment/status/{order_no}')
    order = r.json()['order']
    assert order['status'] == 'cancelled'
    print(f"   订单状态: {order['status']}")
    
    r = s.get(BASE_URL + '/api/payment/orders')
    orders = r.json()['orders']
    paid_orders = [o for o in orders if o['status'] == 'paid']
    assert len(paid_orders) == 0
    print(f"   确认: 无已支付订单，会员未激活")
    
    return True

def test_9_cannot_double_pay():
    s = fresh_session()
    r1 = s.post(BASE_URL + '/api/payment/create', json={
        'plan': '专业版', 'period': 'monthly', 'pay_method': 'wechat'
    })
    assert r1.json().get('success') == True
    
    r2 = s.post(BASE_URL + '/api/payment/create', json={
        'plan': '专业版', 'period': 'monthly', 'pay_method': 'wechat'
    })
    result = r2.json()
    assert result.get('success') == False
    assert '待支付订单' in result.get('message', '')
    print(f"   正确拦截: {result['message']}")
    
    return True

def test_10_cannot_pay_already_paid():
    s = fresh_session()
    r = s.post(BASE_URL + '/api/payment/create', json={
        'plan': '专业版', 'period': 'monthly', 'pay_method': 'wechat'
    })
    order_no = r.json()['order']['order_no']
    s.post(BASE_URL + f'/api/payment/simulate/{order_no}', json={'action': 'success'})
    
    r = s.post(BASE_URL + f'/api/payment/simulate/{order_no}', json={'action': 'success'})
    result = r.json()
    assert result.get('success') == False
    print(f"   正确拦截: {result['message']}")
    
    return True

def test_11_premium_features_after_payment():
    s = fresh_session()
    r = s.post(BASE_URL + '/api/payment/create', json={
        'plan': '专业版', 'period': 'monthly', 'pay_method': 'wechat'
    })
    order_no = r.json()['order']['order_no']
    s.post(BASE_URL + f'/api/payment/simulate/{order_no}', json={'action': 'success'})
    
    r = s.post(BASE_URL + '/api/optimize', json={
        'content': '这是一个测试文案。',
        'type': 'seo'
    })
    result = r.json()
    assert result.get('success') == True
    print(f"   SEO优化功能: 可用 ✓")
    
    r = s.post(BASE_URL + '/api/copywriting/generate', json={
        'template_id': 4,
        'params': {'brand': '测试品牌', 'mission': '测试理念', 'history': '测试历程', 'audience': '测试受众'}
    })
    result = r.json()
    assert result.get('success') == True
    print(f"   会员模板: 可用 ✓")
    
    return True

def test_12_no_premium_features_without_payment():
    s = fresh_session()
    
    r = s.post(BASE_URL + '/api/optimize', json={
        'content': '测试文案', 'type': 'seo'
    })
    assert r.status_code == 403
    print(f"   SEO优化功能: 不可用 (403) ✓")
    
    r = s.post(BASE_URL + '/api/copywriting/generate', json={
        'template_id': 4,
        'params': {'brand': '测试', 'mission': '测试', 'history': '测试', 'audience': '测试'}
    })
    assert r.status_code == 403
    print(f"   会员模板: 不可用 (403) ✓")
    
    return True

def test_13_switch_to_free():
    s = fresh_session()
    r = s.post(BASE_URL + '/api/payment/create', json={
        'plan': '专业版', 'period': 'monthly', 'pay_method': 'wechat'
    })
    order_no = r.json()['order']['order_no']
    s.post(BASE_URL + f'/api/payment/simulate/{order_no}', json={'action': 'success'})
    
    r = s.post(BASE_URL + '/api/membership/subscribe', json={'plan': '免费版'})
    result = r.json()
    assert result.get('success') == True
    print(f"   切换结果: {result['message']}")
    
    return True

def test_14_invalid_pay_method():
    s = fresh_session()
    r = s.post(BASE_URL + '/api/payment/create', json={
        'plan': '专业版', 'period': 'monthly', 'pay_method': 'bank_transfer'
    })
    result = r.json()
    assert result.get('success') == False
    assert '不支持' in result.get('message', '')
    print(f"   正确拦截: {result['message']}")
    
    return True

def test_15_free_plan_no_payment():
    s = fresh_session()
    r = s.post(BASE_URL + '/api/payment/create', json={
        'plan': '免费版', 'period': 'monthly', 'pay_method': 'wechat'
    })
    result = r.json()
    assert result.get('success') == False
    assert '无需支付' in result.get('message', '')
    print(f"   正确拦截: {result['message']}")
    
    return True

def test_16_already_subscribed():
    s = fresh_session()
    r = s.post(BASE_URL + '/api/payment/create', json={
        'plan': '专业版', 'period': 'monthly', 'pay_method': 'wechat'
    })
    order_no = r.json()['order']['order_no']
    s.post(BASE_URL + f'/api/payment/simulate/{order_no}', json={'action': 'success'})
    
    r = s.post(BASE_URL + '/api/payment/create', json={
        'plan': '专业版', 'period': 'monthly', 'pay_method': 'wechat'
    })
    result = r.json()
    assert result.get('success') == False
    assert '已订阅' in result.get('message', '') or '有效期内' in result.get('message', '')
    print(f"   正确拦截: {result['message']}")
    
    return True

def test_17_payment_orders_list():
    s = fresh_session()
    s.post(BASE_URL + '/api/payment/create', json={
        'plan': '专业版', 'period': 'monthly', 'pay_method': 'wechat'
    })
    
    r = s.get(BASE_URL + '/api/payment/orders')
    result = r.json()
    assert result.get('success') == True
    assert len(result['orders']) >= 1
    print(f"   订单数量: {len(result['orders'])}")
    
    return True

def test_18_wechat_callback():
    s = fresh_session()
    r = s.post(BASE_URL + '/api/payment/create', json={
        'plan': '专业版', 'period': 'monthly', 'pay_method': 'wechat'
    })
    j = r.json()
    order_no = j['order']['order_no']
    callback_secret = j['order']['callback_secret']
    
    amount_fen = str(int(29.9 * 100))
    r = requests.post(BASE_URL + '/api/payment/callback/wechat', json={
        'out_trade_no': order_no,
        'total_fee': amount_fen,
        'result_code': 'SUCCESS',
        'transaction_id': 'WX_TEST_TX_123456',
        'callback_secret': callback_secret,
    })
    result = r.json()
    assert result.get('return_code') == 'SUCCESS'
    print(f"   微信回调: {result}")
    
    r = s.get(BASE_URL + f'/api/payment/status/{order_no}')
    order = r.json()['order']
    assert order['status'] == 'paid'
    assert order['transaction_id'] == 'WX_TEST_TX_123456'
    print(f"   订单已通过微信回调确认支付，会员已激活")
    
    return True

def test_19_alipay_callback():
    s = fresh_session()
    r = s.post(BASE_URL + '/api/payment/create', json={
        'plan': '企业版', 'period': 'yearly', 'pay_method': 'alipay'
    })
    j = r.json()
    order_no = j['order']['order_no']
    callback_secret = j['order']['callback_secret']
    
    r = requests.post(BASE_URL + '/api/payment/callback/alipay', data={
        'out_trade_no': order_no,
        'total_amount': '999.00',
        'trade_status': 'TRADE_SUCCESS',
        'trade_no': 'ALI_TEST_TX_789012',
        'callback_secret': callback_secret,
    })
    assert r.text == 'success'
    print(f"   支付宝回调: success")
    
    r = s.get(BASE_URL + f'/api/payment/status/{order_no}')
    order = r.json()['order']
    assert order['status'] == 'paid'
    assert order['transaction_id'] == 'ALI_TEST_TX_789012'
    print(f"   订单已通过支付宝回调确认支付，会员已激活")
    
    return True

def test_20_nonexistent_order():
    s = fresh_session()
    r = s.get(BASE_URL + '/api/payment/status/PAY_FAKE_ORDER_12345')
    result = r.json()
    assert result.get('success') == False
    assert '不存在' in result.get('message', '')
    print(f"   正确拦截: {result['message']}")
    
    return True

def test_21_membership_page_render():
    s = fresh_session()
    r = s.get(BASE_URL + '/membership', allow_redirects=True)
    assert r.status_code == 200
    assert '微信支付' in r.text
    assert '支付宝' in r.text
    assert '支付记录' in r.text
    assert 'payModal' in r.text
    print(f"   页面包含微信支付选项 ✓")
    print(f"   页面包含支付宝选项 ✓")
    print(f"   页面包含支付记录 ✓")
    print(f"   页面包含支付弹窗 ✓")
    
    return True

def main():
    print("=" * 60)
    print("🧪 AI营销文案平台 - 支付功能完整测试")
    print("=" * 60)
    
    run_test("1. 免费用户无会员权限", test_1_free_user_no_premium)
    run_test("2. 付费套餐不能直接订阅", test_2_cannot_subscribe_without_payment)
    run_test("3. 创建微信支付订单", test_3_create_wechat_payment)
    run_test("4. 创建支付宝支付订单", test_4_create_alipay_payment)
    run_test("5. 查询支付订单状态", test_5_check_payment_status)
    run_test("6. 模拟支付成功→会员激活", test_6_simulate_payment_success)
    run_test("7. 模拟支付失败→会员不激活", test_7_simulate_payment_failure)
    run_test("8. 取消订单→会员不激活", test_8_cancel_order)
    run_test("9. 不能重复创建待支付订单", test_9_cannot_double_pay)
    run_test("10. 已支付订单不能再次支付", test_10_cannot_pay_already_paid)
    run_test("11. 支付成功后可使用会员功能", test_11_premium_features_after_payment)
    run_test("12. 未支付不能使用会员功能", test_12_no_premium_features_without_payment)
    run_test("13. 切换回免费版", test_13_switch_to_free)
    run_test("14. 无效支付方式被拒绝", test_14_invalid_pay_method)
    run_test("15. 免费版无需支付", test_15_free_plan_no_payment)
    run_test("16. 已订阅不能重复订阅", test_16_already_subscribed)
    run_test("17. 支付订单列表", test_17_payment_orders_list)
    run_test("18. 微信支付回调", test_18_wechat_callback)
    run_test("19. 支付宝支付回调", test_19_alipay_callback)
    run_test("20. 查询不存在订单", test_20_nonexistent_order)
    run_test("21. 会员页面正确渲染", test_21_membership_page_render)
    
    print(f"\n{'='*60}")
    print("📊 测试结果汇总")
    print(f"{'='*60}")
    print(f"总测试项: {passed + failed}")
    print(f"✅ 通过: {passed}")
    print(f"❌ 失败: {failed}")
    print(f"通过率: {passed/(passed+failed)*100:.1f}%")
    
    if failed == 0:
        print("\n🎉 所有测试通过！支付功能完整验证成功！")
        return 0
    else:
        print(f"\n⚠️  有 {failed} 项测试失败，请检查相关功能")
        return 1

if __name__ == '__main__':
    sys.exit(main())
