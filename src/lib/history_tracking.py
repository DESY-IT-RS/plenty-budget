"""
for every "step" in the forecast, we should keep min() and max() of the renewable share we have seen over time
the "now" step can be tracked then in prometheus, so we end up with a min, and a max curve.
"""

import json
import logging
import time
import datetime


def _load_forecast_minmax():
    try:
        with open("./forecast_minmax.json", "r") as f:
            forecast_minmax = json.load(f)
            # int-timestamps are strings after conversion to json....
            # convert back to ints, to avoid confusion later.
            return {int(k): v for k, v in forecast_minmax.items()}
    except Exception as e:
        logging.error(f"cant load forecast minmax: {e}")
        return {}
    return forecast_minmax


def _save_forecast_minmax(forecast_minmax):
    with open("./forecast_minmax.json", "w+") as f:
        json.dump(forecast_minmax, f)


def _budget_forecast_list_to_dict(budget_forecast_list):
    """
    we keep the budget as a list - just take every element behind the timestamp as a key, for easier handling
    """
    forecast_dict = dict()
    for i in budget_forecast_list:
        ts = i["unix_seconds"]
        forecast_dict[ts] = i
    return forecast_dict


def _delete_outdated_minmax(forecast_minmax):
    # cut of all steps that are outdated
    for ts in list(forecast_minmax.keys()):
        if int(ts) < time.time():  # keys are strings... convert.
            logging.debug(
                f"deleting outdated step: {ts} ({datetime.datetime.utcfromtimestamp(ts)})"
            )
            del forecast_minmax[ts]
    return forecast_minmax


def _update_forecast_minmax(forecast_minmax, current_forecast_dict):
    logging.debug("updating forecast history minmax")

    all_timestamps = set(forecast_minmax.keys()).union(
        set(current_forecast_dict.keys())
    )
    # update every forecast_minmax with the current forecast values
    for ts in sorted(all_timestamps):
        logging.debug(f"timestamp {ts} ({datetime.datetime.utcfromtimestamp(ts)})")
        if not forecast_minmax.get(ts, False):
            # new step in forecast, add defaults
            logging.debug(f"initializing new timestamp {ts}")
            forecast_minmax[ts] = dict(ren_share_min=10_000, ren_share_max=-1)
        if not current_forecast_dict.get(ts, False):
            # timestamp is not in forecast (anymore?) - so nothing to update.
            # skip.
            logging.warn(
                f"timestamp {ts} is in history, but not in forecast - not updating"
            )
            continue

        current_ren_share = current_forecast_dict[ts]["ren_share"]

        ren_share_min = forecast_minmax[ts]["ren_share_min"]
        ren_share_max = forecast_minmax[ts]["ren_share_max"]
        if current_ren_share < ren_share_min:
            logging.debug(f"updating min: {current_ren_share}")
            forecast_minmax[ts]["ren_share_min"] = current_ren_share
        if current_ren_share > ren_share_max:
            logging.debug(f"updating max: {current_ren_share}")
            forecast_minmax[ts]["ren_share_max"] = current_ren_share

    return forecast_minmax


def update_history(current_forecast):
    """
    update min and max values for all timestamps
    delete outdated timestamps
    """
    current_forecast_dict = _budget_forecast_list_to_dict(current_forecast)
    forecast_minmax = _load_forecast_minmax()
    logging.debug(f"loaded minmax: {forecast_minmax}")

    forecast_minmax = _delete_outdated_minmax(forecast_minmax)
    updated_forecast_minmax = _update_forecast_minmax(
        forecast_minmax, current_forecast_dict
    )
    _save_forecast_minmax(updated_forecast_minmax)


def get_history_metrics_earliest_ren_share():
    """
    returns min and max renewable share for the earliest timestamp
    (ideally called after update_history)
    """
    forecast_minmax = _load_forecast_minmax()
    forecast_minmax_earliest_timestamp = sorted(forecast_minmax.keys())[0]
    current_ren_share_minmax = forecast_minmax[forecast_minmax_earliest_timestamp]
    logging.debug(f"minmax for {forecast_minmax_earliest_timestamp} \
                ({datetime.datetime.utcfromtimestamp(int(forecast_minmax_earliest_timestamp))}) \
                is {current_ren_share_minmax}")

    return current_ren_share_minmax
