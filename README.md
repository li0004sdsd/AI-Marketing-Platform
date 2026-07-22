# AI-Marketing-Platform

## 项目简介

AI-Marketing-Platform 是一个基于 Flask 的 AI 营销文案生成平台，集成 DeepSeek 大模型 API，帮助用户快速生成营销文案。项目内置用户注册登录、微信支付与支付宝支付回调处理等功能，并配套了多个 pytest 测试文件覆盖支付安全与接口逻辑。

## 技术栈

后端采用 Flask 3 + Flask-SQLAlchemy + Flask-Login，数据库使用 SQLite，通过 python-dotenv 管理环境变量，使用 Gunicorn 作为生产环境 WSGI 服务器，并通过 Dockerfile 与 docker-compose 支持容器化部署。

## 主要功能

基于 DeepSeek API 实现营销文案自动生成，支持用户注册、登录与会话管理，包含微信支付与支付宝支付回调处理（带来源 IP 校验与频率限制），并通过 flake8、bandit 进行代码规范与安全静态检查。

## 测试

项目包含 test_app.py、test_payment.py、test_security.py 等测试文件，使用 pytest 覆盖核心业务逻辑与支付安全场景，可通过 pytest.ini 配置运行。

## 部署

项目提供 Dockerfile、docker-compose.yml 与 entrypoint.sh，支持一键容器化部署。
