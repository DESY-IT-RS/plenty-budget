import requests
import json
import datetime
import logging

import click
from dotenv import load_dotenv

from lib.helpers import sort_stats_by_hs_w, get_max_watt_usage
from lib import hs23_results
from lib.history_tracking import update_history, get_history_metrics_earliest_ren_share

logging.basicConfig(level=logging.DEBUG)

url = "https://api.energy-charts.info/ren_share_forecast?country=de"


def get_metrics_file(max_watts, next_forecasts) -> str:
    power_budget = next_forecasts[0].get("power_budget", 0)
    renewable_share = next_forecasts[0].get("ren_share", 0)

    metrics = f"""
# HELP maximum power draw of the cluster
# TYPE plenty_max_watts gauge
plenty_max_watts {max_watts}

# HELP power budget of the cluster
# TYPE plenty_power_budget_watts gauge
plenty_power_budget_watts {power_budget}

# HELP current renewable share in the power grid
# TYPE plenty_renewable_share gauge
plenty_renewable_share {renewable_share}

"""
    return metrics


def get_history_metrics_file(current_min, current_max) -> str:
    metrics = f"""
# HELP min value we have seen forecasted
# TYPE plenty_historical_ren_share_min gauge
plenty_historical_ren_share_min {current_min}

# HELP max value we have seen forecasted
# TYPE plenty_historical_ren_share_max gauge
plenty_historical_ren_share_max {current_max}

"""
    return metrics


def get_ren_share_forecast() -> (bool, list):
    res = requests.get(url)
    logging.debug(f"response status code: {res.status_code}")
    if res.status_code > 299:
        res.raise_for_status()
        return False, res
    d = res.json()

    # for debugging...
    # import time
    # with open(f"./forecast_{time.time()}.json", "w+") as f:
    #     json.dump(d, f, indent=2)

    logging.debug(f"fetched forecast: {d}")
    return True, d


def format_forecast(forecast):
    """
    the forecast values come as lists in a dict, like
    {
        "unix_seconds": [1, 2, 3]
        "ren_share": [20, 25, 30]
    }
    we transform this to
    {
        {
        "unix_seconds": 1,
        "ren_share": 20
        },
        {
        "unix_seconds": 2,
        "ren_share": 25
        },
        ...
    }
    """
    res = []

    # for some reason, solar forecast is shorter
    # ...just take whatever is the shortest for now
    m = min(
        len(forecast["unix_seconds"]),
        len(forecast["ren_share"]),
        # len(forecast["solar_share"]),
        # len(forecast["wind_onshore_share"]),
        # len(forecast["wind_offshore_share"]),
    )
    if m == 0:
        logging.error("fetched forecast is empty!!")
        # todo: return empty list here?
        # does it make sense to continue...?
        exit(1)

    for x in range(m):
        idx = x - 1
        unix_seconds = forecast["unix_seconds"][idx]
        timestamp = datetime.datetime.fromtimestamp(
            forecast["unix_seconds"][idx]
        ).isoformat()
        ren_share = forecast["ren_share"][idx]
        # solar_share = forecast["solar_share"][idx]
        # wind_onshore_share = forecast["wind_onshore_share"][idx]
        # wind_offshore_share = forecast["wind_offshore_share"][idx]

        res.append(
            dict(
                ren_share=ren_share,
                unix_seconds=unix_seconds,
                timestamp=timestamp,
                # solar_share=solar_share,
                # wind_offshore_share=wind_offshore_share,
                # wind_onshore_share=wind_onshore_share,
            )
        )
    sorted_res = sorted(res, key=lambda d: d["unix_seconds"])
    return sorted_res


def get_next_forecasts(forecast_list):
    """
    cut off old forecasts
    """
    now = datetime.datetime.now().timestamp()
    for i, fc in enumerate(forecast_list):
        if fc["unix_seconds"] > now:
            return forecast_list[i:]


def add_power_budget(forecast_list, max_watts):
    """
    naive first implementation:
    set $ren_share percent of the max_watts of the cluster
    """
    for fc in forecast_list:
        ren_share = fc["ren_share"]

        # "ren_share": 40.6,
        fc["power_budget"] = max_watts * (ren_share / 100)
    return forecast_list


def fetch_forecast_add_budget(max_watts):
    ok, fc = get_ren_share_forecast()
    if ok:
        fc_dict = format_forecast(fc)
        next_forecasts = get_next_forecasts(fc_dict)
        next_forecasts = add_power_budget(next_forecasts, max_watts)
        logging.debug(f"got forecast: {next_forecasts}")
        return next_forecasts
    else:
        res = fc
        logging.error("error fetching forecast")
        logging.error(res.text)
        exit(1)


cli = click.Group()
load_dotenv()


@cli.command()
@click.option(
    "--max-watts",
    type=int,
    help="maximum power draw of the cluster, when all instances are up and draw as much as possible",
    envvar="MAX_WATTS",
)
@click.option(
    "--benchmark-url",
    type=str,
    envvar="BENCHMARK_URL",
    help="url to the benchmark result csv",
)
@click.option(
    "--hostlist",
    type=click.Path(exists=True),
    envvar="HOSTLIST",
)
@click.option(
    "--budget-file",
    type=click.Path(),
    envvar="BUDGET_FILE",
    help="where to write the budget-forecast json file",
)
@click.option(
    "--metrics-file",
    type=click.Path(),
    envvar="METRICS_FILE",
    help="path to write prometheus metrics to",
)
@click.option(
    "--history-minmax-metrics-file",
    type=click.Path(),
    envvar="HISTORY_MINMAX_METRICS_FILE",
    help="path to write prometheus history metrics to",
)
def budget(
    max_watts,
    budget_file,
    metrics_file,
    history_minmax_metrics_file,
    benchmark_url,
    hostlist,
):
    if not budget_file:
        logging.error("no target file")
        exit(1)
    if not max_watts:
        if not benchmark_url and hostlist:
            logging.error(
                "either `max_watts` or `benchmark_url` and `hostlist` have to be specified!"
            )
            exit(1)
        # max watts not specified - get max power draw from benchmarks
        with open(hostlist, "r") as f:
            hostlist = f.read().splitlines()
            try:
                results = hs23_results.fetch(benchmark_url, hostlist)
            except Exception as e:
                logging.error("error fetching hepscore results")
                logging.error(e)
                exit(1)

        ordered_results = sort_stats_by_hs_w(results)
        max_watts = get_max_watt_usage(ordered_results)

    next_forecasts = fetch_forecast_add_budget(max_watts)
    if next_forecasts:
        with open(budget_file, "w+") as f:
            json.dump(next_forecasts, f, indent=2)
    else:
        logging.error("error getting forecasts")
        pass

    if metrics_file:
        if next_forecasts:
            metrics = get_metrics_file(max_watts, next_forecasts)
            with open(metrics_file, "w+") as f:
                f.write(metrics)

    update_history(next_forecasts)
    if history_minmax_metrics_file:
        current_metrics = get_history_metrics_earliest_ren_share()
        metrics = get_history_metrics_file(
            current_metrics["ren_share_min"], current_metrics["ren_share_max"]
        )
        with open(history_minmax_metrics_file, "w+") as f:
            f.write(metrics)
