
from ax.service.ax_client import AxClient
from ax.service.utils.instantiation import ObjectiveProperties
import models.fakes





from ax.plot.slice import plot_slice
from ax.plot.contour import plot_contour





def BO() -> None:
    ax = AxClient()
    

    ax.create_experiment(
        name="adaptive_data_collection",
        parameters=[
            {"name":"x","type":"range","bounds":[-10.0,14.0], "value_type": "float"},
            {"name":"y","type":"range","bounds":[-10.0,10.0], "value_type": "float"},
            {"name":"z","type":"range","bounds":[-10.0,10.0], "value_type": "float"},
            {"name":"x1","type":"range","bounds":[-10.0,14.0], "value_type": "float"},
            {"name":"x2","type":"range","bounds":[-10.0,10.0], "value_type": "float"},
            {"name":"x3","type":"range","bounds":[-10.0,10.0], "value_type": "float"}
        ],
        objectives={
            "cost_gbp": ObjectiveProperties(minimize=False, threshold=8.0),
            "time": ObjectiveProperties(minimize=False, threshold=-1.0)
            }
    )
    print(ax.metric_names)
    def evaluate(params):
        x, y, z = params["x"], params["y"], params["z"]
        x1, x2, x3 = params["x1"], params["x2"], params["x3"]
        return {
            "cost_gbp": models.fakes.f1(x,y,z),
            "time": models.fakes.f2(x1, x2, x3)
        }

    for _ in range(100):  # few dozen high-value trials
        params, tid = ax.get_next_trial()
        metrics = evaluate(params)
        ax.complete_trial(tid, raw_data=metrics)

    best_params, _ = ax.get_best_parameters()
    best_trial = ax.get_best_trial()
    print(best_params)
    print(best_trial)
    print(ax.generation_strategy)

    
    # 1D slice (vary x, fix y,z at best or at status_quo)
    #fig1 = plot_slice(model=ax.generation_strategy.adapter, metric_name=ax.metric_definitions, param_name="x")
    # 2D contour (vary x and y, fix z)
    #fig2 = plot_contour(model=ax.generation_strategy.adapter, metric_name=ax.metric_definitions, param_x="x", param_y="y")

    #import plotly.io as pio
    #pio.show(fig1); pio.show(fig2)