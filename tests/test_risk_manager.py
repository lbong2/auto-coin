"""core/risk_manager.py 단위 테스트"""

import pytest
from core.risk_manager import (
    RiskCheck,
    calc_position_size,
    check_consecutive_losses,
    check_daily_loss,
    check_max_drawdown,
    validate_entry,
)


class TestCalcPositionSize:
    def test_normal(self, monkeypatch):
        """정상 ATR에서 수량 계산: (100 * 0.02) / (50 * 1.5) = 0.0267"""
        monkeypatch.setattr("config.settings.RISK_PER_TRADE", 0.02)
        monkeypatch.setattr("config.settings.ATR_SL_MULTIPLIER", 1.5)
        monkeypatch.setattr("config.settings.MIN_ORDER_QTY", 0.01)
        qty = calc_position_size(balance=100.0, atr=50.0)
        expected = round(100 * 0.02 / (50 * 1.5), 4)
        assert qty == expected

    def test_zero_atr(self):
        """ATR=0 → 0.0 반환"""
        assert calc_position_size(100.0, 0.0) == 0.0

    def test_negative_atr(self):
        """ATR<0 → 0.0 반환"""
        assert calc_position_size(100.0, -10.0) == 0.0

    def test_min_qty_applied(self, monkeypatch):
        """계산 결과 < MIN_ORDER_QTY → 최소 수량 적용"""
        monkeypatch.setattr("config.settings.RISK_PER_TRADE", 0.02)
        monkeypatch.setattr("config.settings.ATR_SL_MULTIPLIER", 1.5)
        monkeypatch.setattr("config.settings.MIN_ORDER_QTY", 0.01)
        # 매우 큰 ATR로 작은 수량 유도
        qty = calc_position_size(balance=1.0, atr=5000.0)
        assert qty == 0.01

    def test_large_balance(self, monkeypatch):
        """큰 잔고에서도 정상 계산"""
        monkeypatch.setattr("config.settings.RISK_PER_TRADE", 0.02)
        monkeypatch.setattr("config.settings.ATR_SL_MULTIPLIER", 1.5)
        monkeypatch.setattr("config.settings.MIN_ORDER_QTY", 0.01)
        qty = calc_position_size(balance=10000.0, atr=50.0)
        expected = round(10000 * 0.02 / (50 * 1.5), 4)
        assert qty == expected


class TestCheckDailyLoss:
    def test_within_limit(self, monkeypatch):
        """손실 한도 내 → allowed=True"""
        monkeypatch.setattr("config.settings.MAX_DAILY_LOSS", 0.06)
        result = check_daily_loss(daily_pnl=-5.0, balance=100.0)
        assert result.allowed is True

    def test_exceeded(self, monkeypatch):
        """한도 초과 → allowed=False"""
        monkeypatch.setattr("config.settings.MAX_DAILY_LOSS", 0.06)
        result = check_daily_loss(daily_pnl=-7.0, balance=100.0)
        assert result.allowed is False

    def test_exact_boundary(self, monkeypatch):
        """정확히 -6.0 (한도 경계) → allowed=False (<=)"""
        monkeypatch.setattr("config.settings.MAX_DAILY_LOSS", 0.06)
        result = check_daily_loss(daily_pnl=-6.0, balance=100.0)
        assert result.allowed is False

    def test_positive_pnl(self, monkeypatch):
        """양수 PnL → allowed=True"""
        monkeypatch.setattr("config.settings.MAX_DAILY_LOSS", 0.06)
        result = check_daily_loss(daily_pnl=10.0, balance=100.0)
        assert result.allowed is True


class TestCheckConsecutiveLosses:
    def test_pass(self, monkeypatch):
        """연패 아님 → allowed=True"""
        monkeypatch.setattr("config.settings.MAX_CONSECUTIVE_LOSSES", 3)
        result = check_consecutive_losses([True, False, True, False])
        assert result.allowed is True

    def test_blocked(self, monkeypatch):
        """3연패 → allowed=False"""
        monkeypatch.setattr("config.settings.MAX_CONSECUTIVE_LOSSES", 3)
        result = check_consecutive_losses([True, False, False, False])
        assert result.allowed is False

    def test_short_history(self, monkeypatch):
        """이력 부족 → allowed=True"""
        monkeypatch.setattr("config.settings.MAX_CONSECUTIVE_LOSSES", 3)
        result = check_consecutive_losses([False, False])
        assert result.allowed is True

    def test_empty_history(self, monkeypatch):
        """빈 이력 → allowed=True"""
        monkeypatch.setattr("config.settings.MAX_CONSECUTIVE_LOSSES", 3)
        result = check_consecutive_losses([])
        assert result.allowed is True

    def test_all_wins(self, monkeypatch):
        """전승 → allowed=True"""
        monkeypatch.setattr("config.settings.MAX_CONSECUTIVE_LOSSES", 3)
        result = check_consecutive_losses([True, True, True, True])
        assert result.allowed is True


class TestCheckMaxDrawdown:
    def test_within(self, monkeypatch):
        """MDD 한도 내 → allowed=True"""
        monkeypatch.setattr("config.settings.MAX_DRAWDOWN", 0.20)
        result = check_max_drawdown(balance=90.0, peak_balance=100.0)
        assert result.allowed is True

    def test_exceeded(self, monkeypatch):
        """MDD 20% 초과 → allowed=False"""
        monkeypatch.setattr("config.settings.MAX_DRAWDOWN", 0.20)
        result = check_max_drawdown(balance=79.0, peak_balance=100.0)
        assert result.allowed is False

    def test_exact_boundary(self, monkeypatch):
        """정확히 20% → allowed=False (>=)"""
        monkeypatch.setattr("config.settings.MAX_DRAWDOWN", 0.20)
        result = check_max_drawdown(balance=80.0, peak_balance=100.0)
        assert result.allowed is False

    def test_zero_peak(self, monkeypatch):
        """peak_balance=0 → allowed=True (division guard)"""
        monkeypatch.setattr("config.settings.MAX_DRAWDOWN", 0.20)
        result = check_max_drawdown(balance=100.0, peak_balance=0.0)
        assert result.allowed is True


class TestValidateEntry:
    def test_all_pass(self, monkeypatch):
        """모든 조건 통과"""
        monkeypatch.setattr("config.settings.MAX_DAILY_LOSS", 0.06)
        monkeypatch.setattr("config.settings.MAX_CONSECUTIVE_LOSSES", 3)
        monkeypatch.setattr("config.settings.MAX_DRAWDOWN", 0.20)
        result = validate_entry(
            balance=100.0,
            peak_balance=100.0,
            daily_pnl=0.0,
            recent_results=[True, True],
        )
        assert result.allowed is True

    def test_daily_loss_blocks(self, monkeypatch):
        """일일 손실 한도 위반 → 첫 번째 실패"""
        monkeypatch.setattr("config.settings.MAX_DAILY_LOSS", 0.06)
        monkeypatch.setattr("config.settings.MAX_CONSECUTIVE_LOSSES", 3)
        monkeypatch.setattr("config.settings.MAX_DRAWDOWN", 0.20)
        result = validate_entry(
            balance=100.0,
            peak_balance=100.0,
            daily_pnl=-7.0,
            recent_results=[True],
        )
        assert result.allowed is False
        assert "일일 손실" in result.reason

    def test_consecutive_loss_blocks(self, monkeypatch):
        """3연패 → allowed=False"""
        monkeypatch.setattr("config.settings.MAX_DAILY_LOSS", 0.06)
        monkeypatch.setattr("config.settings.MAX_CONSECUTIVE_LOSSES", 3)
        monkeypatch.setattr("config.settings.MAX_DRAWDOWN", 0.20)
        result = validate_entry(
            balance=100.0,
            peak_balance=100.0,
            daily_pnl=0.0,
            recent_results=[False, False, False],
        )
        assert result.allowed is False
        assert "연패" in result.reason

    def test_drawdown_blocks(self, monkeypatch):
        """MDD 위반 → allowed=False"""
        monkeypatch.setattr("config.settings.MAX_DAILY_LOSS", 0.06)
        monkeypatch.setattr("config.settings.MAX_CONSECUTIVE_LOSSES", 3)
        monkeypatch.setattr("config.settings.MAX_DRAWDOWN", 0.20)
        result = validate_entry(
            balance=75.0,
            peak_balance=100.0,
            daily_pnl=0.0,
            recent_results=[True],
        )
        assert result.allowed is False
        assert "드로다운" in result.reason
