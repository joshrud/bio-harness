"""Analysis methods. Each module defines DESCRIPTION, PARAMS, REQUIRES and ``run(df, p, tables)``.

Like the figure templates, methods are plain Python copied verbatim into each run's
``script.py``, so a result reruns without bio-harness installed. ``run`` returns
``(results, summary)`` where results is ``{"main": DataFrame, "<part>": DataFrame, ...}``.
"""
