# File formats

Cities and scenarios are JSON. The exact layout is documented at the top of `src/drcs/scenario_io.py`; `examples/` holds a generated pair.

```
python -m drcs generate-city --size 10 --seed 1 -o examples/city-10.json
python -m drcs generate-scenario --city examples/city-10.json --seed 1 -o examples/flood-10.json
python -m drcs simulate --city examples/city-10.json --scenario examples/flood-10.json
```

Same arguments, same bytes: the generators use one seeded random stream and files are written with fixed key order.
