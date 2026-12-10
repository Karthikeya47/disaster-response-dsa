# Glossary

**Incident**: a reported emergency at one node of the road graph, with a kind (medical, fire, rescue), a severity from 1 (minor) to 5 (life-threatening) and a report time.

**Unit**: one response vehicle or team (ambulance, fire engine, rescue team). Its kind decides which incidents it can serve.

**Depot**: a node where units start and may return (hospital, fire station, rescue base).

**Road graph**: the city as a weighted undirected graph. Nodes are intersections or places; edge weight is travel time in minutes.

**Blocked road**: an edge that exists but cannot be travelled right now. Blocking is reversible; removing is not.

**Urgency**: the order of the incident queue. Higher effective severity first, then earlier report time, then lower id.

**Effective severity**: severity plus an aging bonus that grows with waiting time, so low-severity incidents are not starved.

**Dispatch**: assigning a free unit to a waiting incident and sending it along a route.

**Strategy**: a pluggable dispatch policy (nearest unit, priority greedy, batched optimal).

**Response time**: time from an incident being reported to a unit arriving at it.

**Isolated zone**: a connected component of the open road network that contains no depot. Incidents there cannot be reached by road.

**Scenario**: a timed list of incidents and road events that drives one simulation run.
