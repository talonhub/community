import talon

if hasattr(talon, "test_mode"):
    import datetime as dt
    from unittest.mock import MagicMock

    import pytest

    import core.notifications as debounce_module
    from core.notifications import Actions

    @pytest.fixture
    def mock_talon(monkeypatch):
        monkeypatch.setattr(debounce_module, "notification_last_shown", {})
        mock_actions = MagicMock()
        mock_settings = MagicMock()
        mock_settings.get.return_value = 24.0
        monkeypatch.setattr(debounce_module, "actions", mock_actions)
        monkeypatch.setattr(debounce_module, "settings", mock_settings)
        return mock_actions.app.notify, mock_settings

    @pytest.mark.parametrize(
        "elapsed_hours, interval_hours, should_notify",
        [
            pytest.param(None, 24.0, True, id="first_notification"),
            pytest.param(12.0, 24.0, False, id="within_window"),
            pytest.param(25.0, 24.0, True, id="after_window"),
            pytest.param(0.5, 1.0, False, id="custom_window_within"),
            pytest.param(1.5, 1.0, True, id="custom_window_after"),
        ],
    )
    def test_debounce_notify(mock_talon, elapsed_hours, interval_hours, should_notify):
        mock_notify, mock_settings = mock_talon
        mock_settings.get.return_value = interval_hours

        if elapsed_hours is not None:
            debounce_module.notification_last_shown["test_id"] = (
                dt.datetime.now() - dt.timedelta(hours=elapsed_hours)
            )

        Actions.debounce_notify("test_id", "Title", "Body", subtitle="Sub", sound=True)

        if should_notify:
            mock_notify.assert_called_once_with(
                body="Body", title="Title", subtitle="Sub", sound=True
            )
        else:
            mock_notify.assert_not_called()

    def test_distinct_ids_debounced_independently(mock_talon):
        mock_notify, _ = mock_talon

        Actions.debounce_notify("id_a", "Title A", "Body A")
        Actions.debounce_notify("id_b", "Title B", "Body B")
        Actions.debounce_notify("id_a", "Title A", "Body A duplicate")

        assert mock_notify.call_count == 2
        mock_notify.assert_any_call(
            body="Body A", title="Title A", subtitle="", sound=False
        )
        mock_notify.assert_any_call(
            body="Body B", title="Title B", subtitle="", sound=False
        )
