project_root/
│
├── data/
│   ├── raw/               # cross-sections, material data, sample projects
│   ├── processed/         # standardized training data, normalised sets
│   └── results/           # optimisation runs, Pareto fronts, logs
│
├── models/
│   ├── fakes.py           # Fake functions used for testing
│   ├── surrogate_model.py # GP, RF or ANN surrogate definitions
│   ├── thermal_model.py   # fast thermal calcs (U-value, Psi, etc.)
│   ├── structural_model.py# fast structural calcs (deflection, stress)
│   └── cost_model.py      # optional cost/weight model
│
├── optimization/
│   ├── bayes_opt.py       # Bayesian optimisation engine
│   ├── objectives.py      # objective functions (thermal-focused etc.)
│   ├── constraints.py     # feasibility checks and penalties
│   └── sampling.py        # LHS / Sobol initial sampling
│
├── utils/
│   ├── io_utils.py        # read/write csv, json, data handling
│   ├── geometry_utils.py  # profile geometry calcs
│   ├── plotting.py        # Pareto fronts, scatter plots, sensitivities
│   └── validation.py      # cross-validation, error metrics
│
├── configs/
│   ├── project_A.json     # project specific priorities
│   ├── project_B.json
│   └── model_config.yaml  # hyperparameters, bounds, variable definitions
│
├── notebooks/
│   ├── exploratory.ipynb  # for testing ideas/plots
│   └── validation.ipynb   # checking surrogate accuracy
│
├── deployment/
│   ├── api.py             # REST API for engineers to query the surrogate
│   ├── dashboards.py      # Plotly dashboard for design space exploration
│
├── main.py                # master script to run a full optimisation
└── README.md              # explanation of structure