# Flow chart and description

The three charts below follow `src/drcs/simulation.py` step by step. Figure 1 is the discrete-event loop (`Simulation.run`), Figure 2 is one dispatch round (`Simulation._dispatch`), and Figure 3 is the reroute decision taken for every unit that is moving when a road changes (`Simulation._replan`). Names in the boxes are the names used in the code.

## Figure 1: the discrete-event loop

```mermaid
flowchart TD
    START(["run(until)"]) --> EMPTY{"event heap empty?"}
    EMPTY -- no --> PEEK["peek at the earliest event, time t"]
    PEEK --> LIMIT{"until given and t > until?"}
    LIMIT -- no --> SETNOW["now = t"]
    SETNOW --> SAME{"heap not empty and earliest event time == t?"}
    SAME -- yes --> POP["pop event (t, seq) and its payload"]
    POP --> KIND{"event kind"}
    KIND -- reported --> H_REP["already cancelled: log call-off only. otherwise status = waiting, push into urgency queue, log"]
    KIND -- road --> H_ROAD["block, unblock or set weight, roads_changed = true, replan every trip (Figure 3), log"]
    KIND -- arrived --> H_ARR["close trip, unit and incident on_scene, log response time, schedule resolved at now + service minutes"]
    KIND -- resolved --> H_RES["incident resolved, unit idle, if policy is return: start return trip and schedule returned"]
    KIND -- stopped --> H_STOP["close trip, unit idle at the node where it stopped, if policy is return: start return trip"]
    KIND -- returned --> H_RET["close trip, unit idle at the depot"]
    KIND -- escalated --> H_ESC["ignored if resolved or cancelled, otherwise new severity and update urgency key if the incident is waiting"]
    KIND -- cancelled --> H_CAN["resolved or cancelled: nothing (pending: just mark cancelled). waiting: remove from queue. dispatched: stop the trip. on scene: cancel resolved event, free unit. then status = cancelled. a unit freed on scene starts a return trip if policy is return"]
    H_REP --> SAME
    H_ROAD --> SAME
    H_ARR --> SAME
    H_RES --> SAME
    H_STOP --> SAME
    H_RET --> SAME
    H_ESC --> SAME
    H_CAN --> SAME
    SAME -- no --> CHANGED{"roads_changed?"}
    CHANGED -- yes --> RELABEL["relabel zones: components by union-find, a component with no depot is an isolated zone, log isolated and reconnected"]
    CHANGED -- no --> DISPATCH
    RELABEL --> DISPATCH[["dispatch round (Figure 2)"]]
    DISPATCH --> EMPTY
    EMPTY -- yes --> AFTER["after the loop"]
    LIMIT -- yes --> AFTER
    AFTER --> CHANGED2{"roads_changed?"}
    CHANGED2 -- yes --> RELABEL2["relabel zones"]
    CHANGED2 -- no --> RESULT
    RELABEL2 --> RESULT(["return SimResult: registries, log, metrics, isolated zones"])
```

Description of Figure 1.

1. `run` looks at the event heap. The heap is ordered by `(time, sequence number)`, where the sequence number is the order in which the event was scheduled. If the heap is empty, or the next event is later than the optional `until` limit, the loop ends (step 9).
2. Otherwise the clock jumps straight to the time `t` of the earliest event. There are no fixed ticks: nothing happens between events.
3. The inner loop pops every event whose time equals `t`, one at a time, and calls the handler named after its kind: `reported`, `road`, `arrived`, `resolved`, `stopped`, `returned`, `escalated` or `cancelled`. Events with equal time run in the order they were scheduled. The inner loop looks at the heap again after each handler, so an event that a handler schedules for the same instant `t` is also handled before the dispatcher runs.
4. The handlers do this. `reported` puts the incident in the urgency queue. `road` changes the graph, sets the `roads_changed` flag and replans every unit that is moving (Figure 3). `arrived` starts the on-scene work and schedules `resolved`. `resolved` frees the unit and, under the `return` policy, sends it towards the nearest depot. `stopped` and `returned` free a unit that was taken off its trip or has reached a depot; under the `return` policy a stopped unit then heads for a depot too. `escalated` changes an incident's severity and its place in the queue, and is ignored if the incident is already resolved or cancelled. `cancelled` removes a false alarm wherever it is, and does nothing for a resolved or cancelled incident. A unit freed on scene by a cancellation heads for a depot under the `return` policy. For an incident that is still `pending` it only sets the status to `cancelled`; when the scheduled `reported` event fires, the report handler sees the status, logs the call-off and never queues the incident.
5. When no more events have time `t`, the loop checks the `roads_changed` flag. If a road changed, the open road network is relabelled into connected components with union-find. A component that contains no depot is an isolated zone, and the log records zones that became isolated or reachable again. The flag is true at the very start of a run, so the first pass always relabels.
6. The dispatch round runs once (Figure 2). All events that share a time are applied first, so two incidents reported at the same instant are considered together.
7. A dispatch round can schedule an `arrived` event for the same instant `t` (a unit that is already at the incident). The loop then goes round again for `t` before time moves on.
8. Control returns to step 1.
9. After the loop, the zones are relabelled once more if a road changed after the last relabel (for example a run with no events). `run` then returns a `SimResult` holding the incident and unit registries, the timeline, the metrics and the isolated zones.

## Figure 2: one dispatch round

```mermaid
flowchart TD
    D0(["_dispatch"]) --> D1{"urgency queue empty?"}
    D1 -- yes --> DEND(["return"])
    D1 -- no --> D2["build the idle list: idle units, and returning units offered from the next node they reach"]
    D2 --> D3["snapshot the urgency order: copy the queue into a temporary heap and pop it empty"]
    D3 --> D4{"another incident in the snapshot?"}
    D4 -- yes --> D5{"incident is in an isolated zone and no idle unit is in that zone?"}
    D5 -- yes --> D6["status = cut_off (logged when it becomes cut off), stays in the queue, skipped"]
    D6 --> D4
    D5 -- no --> D7["status = waiting, add to the candidate list"]
    D7 --> D4
    D4 -- no --> D8{"no idle units or no candidates?"}
    D8 -- yes --> DEND
    D8 -- no --> D9["strategy.choose(candidates, idle, route) returns assignments"]
    D9 --> D10{"another assignment?"}
    D10 -- yes --> D11["remove incident from the queue, unit en_route, incident dispatched, store route, log"]
    D11 --> D12["start trip: legs with arrival times, schedule an arrived event at the last arrival time"]
    D12 --> D10
    D10 -- no --> DEND
```

Description of Figure 2.

1. If no incident is waiting, the round ends at once.
2. The idle list contains every unit with status `idle` and every unit with status `returning`. A returning unit is offered from the next node on its way back, and its `location` is set to that node.
3. The urgency queue is copied into a temporary heap, which is popped until empty. This gives the incidents in urgency order (most urgent first) without disturbing the real queue.
4. Each incident is tested for being cut off: it lies in an isolated zone (a component with no depot) and no idle unit is inside that zone. A cut-off incident gets the status `cut_off`, is logged when it becomes cut off, stays in the queue and is skipped, so no route search is spent on it. Every round tests it again, so it is served as soon as a road reconnects the zone. All other incidents get the status `waiting` and join the candidate list.
5. If there are no idle units or no candidates, the round ends.
6. Otherwise the chosen strategy (`PriorityGreedy`, `NearestUnit` or `BatchedOptimal`) receives the candidates in urgency order, the idle units and a `route` function that runs the router (`dijkstra` or `astar`) on the live graph. It returns a list of assignments. The strategy only pairs units with incidents of the same kind that have a finite route.
7. For each assignment the incident leaves the urgency queue, the unit becomes `en_route`, the incident becomes `dispatched`, the route is stored and a `dispatched` line is logged.
8. The trip is started: each road on the path adds its travel time to give an arrival time per node, and one `arrived` event is scheduled at the final arrival time. If the unit was returning to a depot, its old return event is cancelled and the new trip starts from the next node it reaches. If the unit is already at the incident node, the arrival is scheduled for the current instant.

## Figure 3: the reroute decision (`_replan`)

Every road event calls `_replan` once for every trip in flight (units going to an incident, going back to a depot, or being stopped). The unit is at its last reached node `here`, driving towards the next node `next`.

```mermaid
flowchart TD
    R0(["_replan(trip)"]) --> R1["move legs whose time has passed into the trail"]
    R1 --> R2{"no legs left, or trip is already stopping?"}
    R2 -- yes --> REND(["return, nothing to do"])
    R2 -- no --> R3{"road here - next exists and is now blocked?"}
    R3 -- yes --> R4["TURN BACK: waypoint = here, reached at now + time already spent on this road"]
    R3 -- no --> R5["CONTINUE: waypoint = next node, at its planned time"]
    R4 --> R6{"trip is to an incident?"}
    R5 --> R6
    R6 -->|"no, to a depot"| R7["route waypoint to the depot"]
    R7 --> R8{"depot reachable?"}
    R8 -- no --> R9["stop the trip at the waypoint, unit is free when it gets there, log stopped"]
    R8 -- yes --> R10{"new legs differ from old legs?"}
    R10 -- yes --> R11["cancel old returned event, set new legs, schedule returned"]
    R10 -- no --> REND
    R11 --> REND
    R9 --> REND
    R6 -->|"yes, to an incident"| R12["route waypoint to the incident location"]
    R12 --> R13{"incident reachable?"}
    R13 -- no --> R14["UNREACHABLE: stop the trip at the waypoint, incident goes back to the urgency queue as waiting, log abandoned"]
    R13 -- yes --> R15{"new legs differ from old legs?"}
    R15 -- no --> REND
    R15 -- yes --> R16["cancel old arrived event, set new legs, schedule arrived at the new time, log rerouted"]
    R14 --> REND
    R16 --> REND
```

Description of Figure 3.

1. The trip first moves every leg whose time has already passed into its trail, so `here` is the last node the unit has actually reached.
2. If no legs remain (the unit arrives this instant) or the trip is already a stop trip, there is nothing to change and the function returns.
3. The decision between turning back and going on: if the road between `here` and the next node still exists and is now blocked, the unit is on the road that just closed. It cannot finish that road, so it drives back. The waypoint is `here`, and the time it gets there is `now` plus the time it has already spent on this road (it needs the same time to go back as it took to come). Otherwise the unit finishes the road it is on, so the waypoint is the next node at its planned time. The unit is never rerouted in the middle of a road.
4. A trip to a depot is routed from the waypoint to its depot. If the depot cannot be reached, the trip becomes a stop trip: the unit is free once it reaches the waypoint. If it can be reached and the route changed, the old `returned` event is cancelled and a new one is scheduled. This case writes no log line.
5. A trip to an incident is routed from the waypoint to the incident location, with the router run on the current graph.
6. If the incident is unreachable (distance is infinite), the arrival is cancelled, the unit is stopped at the waypoint and will be free there, and the incident goes back into the urgency queue with status `waiting`, ready to be dispatched again when a route exists. The log line is `abandoned`.
7. If the incident is reachable and the new legs equal the old legs, nothing is done. Otherwise the old `arrived` event is cancelled (the heap's O(log n) `remove`), the new legs are stored, a new `arrived` event is scheduled and a `rerouted` line is logged. This also covers a road that became slower or faster, and a cleared road that opens a shortcut.
