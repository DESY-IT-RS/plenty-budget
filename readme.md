# plenty-budget

A simple tool to generate a budget for your miniplenty-controlled HTCondor cluster.


## setup
    
Install all requirements to a new virtual environment:

    python -m venv env
    . env/bin/activate

    # or, if you use fish
    . env/bin/activate.fish

    pip install -e .[dev]
   

Then, copy `.env.dist` to `.env` and edit according to your needs


## usage

Run `plenty-budget` with

    plenty_budget budget

This will generate a json file with the budget at `/tmp/plenty_budget_out.json`, or whatever you set as `BUDGET_FILE` in your `.env`.


For a more permanent installation, it is recommended to run this tool as a systemd unit. Example unit files can be found in `systemd_units/`.


### prometheus metrics

`plenty-budget` can also generate prometheus metrics files for the prometheus textfile collector. To enable, set `METRICS_FILE` and `HISTORY_MINMAX_METRICS_FILE` in your `.env` - there is an example in `.env.dist`.


