# Phase 3: 알림 & 대시보드 - 구현 계획

## 목표
- 텔레그램 알림: 진입/청산/일일 리포트/에러 알림
- Streamlit 대시보드: 잔고 추이, 거래 내역, 일별 성과, 설정 확인

## 구현 파일

### 신규
- `notify/__init__.py` - 패키지
- `notify/telegram.py` - 텔레그램 알림 (requests로 Bot API 직접 호출)
- `dashboard/__init__.py` - 패키지
- `dashboard/app.py` - Streamlit 대시보드

### 수정
- `config/settings.py` - TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID 추가
- `core/order_manager.py` - notifier 파라미터 추가
- `main.py` - 텔레그램 연동, 일일 리포트 발송
- `pyproject.toml` - streamlit 의존성 추가

## 텔레그램 알림 형식
- PRD §4 형식 준수 (진입/청산/일일 리포트)
- 토큰 미설정 시 로깅만, 봇 안정성 우선
