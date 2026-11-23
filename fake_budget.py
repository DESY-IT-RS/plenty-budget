import click
import logging
import datetime
import json

from dotenv import load_dotenv

cli = click.Group()
load_dotenv()


def gen_fake_budget(
    ren_share,
    max_watts,
    start_datetime: datetime.datetime,
):
    tmp_datetime = start_datetime

    end_datetime = start_datetime + datetime.timedelta(hours=24)

    budget = []

    while tmp_datetime < end_datetime:
        tmp_datetime += datetime.timedelta(minutes=30)

        budget.append(
            dict(
                ren_share=ren_share,
                power_budget=max_watts * (ren_share / 100),
                unix_seconds=tmp_datetime.timestamp(),
                timestamp=tmp_datetime.isoformat(),
            )
        )
    return budget


@cli.command()
@click.option(
    "--max-watts",
    type=int,
    help="maximum power draw of the cluster, when all instances are up and draw as much as possible",
    envvar="MAX_WATTS",
)
@click.option(
    "--budget-file",
    type=click.Path(),
    envvar="BUDGET_FILE",
    help="where to write the budget-forecast json file",
)
@click.option(
    "--ren-share",
    type=int,
    help="the budget you want to generate",
)
@click.option(
    "--start-datetime",
    type=click.DateTime(),
    help="the budget you want to generate",
)
def fake_budget(max_watts, budget_file, ren_share, start_datetime):
    if not budget_file:
        logging.error("no target file")
        exit(1)
    if not max_watts:
        logging.error("no max watts")
        exit(1)
    if not start_datetime:
        start_datetime = datetime.datetime.now()

    next_forecasts = gen_fake_budget(ren_share, max_watts, start_datetime)
    with open(budget_file, "w+") as f:
        json.dump(next_forecasts, f, indent=2)


cli()
