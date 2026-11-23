from history_tracking import _update_forecast_minmax


def test_update_forecast_minmax():
    forecast_minmax = {
        1: {
            "ren_share_min": 20,
            "ren_share_max": 20,
        }
    }

    current_forecast_dict = {
        1: {"ren_share": 30},
        2: {"ren_share": 40},
    }

    updated_minmax = _update_forecast_minmax(forecast_minmax, current_forecast_dict)
    # update existing value in minmax
    # min doesnt change
    # max gets updated
    assert updated_minmax[1]["ren_share_min"] == 20
    assert updated_minmax[1]["ren_share_max"] == 30

    # new value in forecast - should be added and set to the first value
    assert updated_minmax[2]["ren_share_min"] == 40
    assert updated_minmax[2]["ren_share_max"] == 40
