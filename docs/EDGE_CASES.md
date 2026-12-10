# Edge cases

Every row is pinned by one named test in `tests/test_edge_cases.py`. "KeyError", "ValueError" and "IndexError" are deliberate, documented failures: the call is rejected and the object is left unchanged. All other rows describe a result the program produces without raising.

| Edge case | Defined behaviour | Test |
| --- | --- | --- |
| Pop or peek on an empty heap | `IndexError`; `len` is 0 and the heap is falsy | `test_empty_heap_pop_and_peek_raise_index_error` |
| Remove, update or key lookup of an absent heap item | `KeyError` | `test_empty_heap_remove_update_and_key_of_raise_key_error` |
| Heap drained back to empty | Behaves like a new heap and can be refilled | `test_heap_drained_to_empty_behaves_like_a_new_heap` |
| Dequeue or peek on an empty ring queue | `IndexError`; `len` is 0 | `test_empty_ring_queue_dequeue_and_peek_raise_index_error` |
| Lookups on an empty hash map | `get` returns the default, `pop` with a default returns it, `[]`, `del` and `pop` without a default raise `KeyError`; iteration is empty | `test_empty_hash_map_lookups_have_defined_results` |
| Empty union-find | 0 sets, `groups()` is `[]`; `find`, `union`, `connected` on an unknown item raise `KeyError` | `test_empty_union_find_has_no_sets_and_unknown_items_raise_key_error` |
| Union of an item with itself | Returns `False`, set count unchanged | `test_union_find_with_one_item_and_self_union` |
| Connectivity on an empty graph | No components, no BFS result, no isolated zones | `test_connectivity_on_an_empty_graph_is_empty` |
| Simulation with nothing in it | Zero metrics, `None` response times, empty log | `test_simulation_with_nothing_in_it_ends_with_zero_metrics` |
| Simulation with no incidents | Units stay idle at home; empty log | `test_simulation_with_no_incidents_leaves_every_unit_idle_at_home` |
| Simulation with no units | Incidents are never assigned; counted as unserved (and cut off, since no depot exists) | `test_simulation_with_no_units_leaves_every_incident_unserved` |
| Incident whose kind no unit has | Stays `waiting` forever, counted unserved, not cut off | `test_incident_with_no_compatible_unit_kind_waits_and_is_unserved` |
| Incident with no compatible kind next to one that has a unit | The incompatible one never blocks the queue | `test_incident_with_no_compatible_kind_does_not_block_a_compatible_one` |
| Incident unreachable from the start (disconnected component) | Status `cut_off`, never dispatched, zone listed in `isolated_zones` | `test_unreachable_incident_from_the_start_is_cut_off_and_never_dispatched` |
| Unreachable from the depot but a unit is inside the same component | Served by that unit | `test_unreachable_incident_is_served_by_a_unit_inside_its_own_component` |
| Graph with no roads at all | Only incidents at a unit's own node are served (response 0); others are cut off | `test_graph_with_no_roads_serves_only_incidents_at_a_unit_location` |
| Routing on a graph with no roads | Dijkstra and A* return distance `inf` and path `[]`; source to itself is `[source]` at 0; every node is its own component | `test_routing_on_a_graph_with_no_roads_finds_no_path_but_does_not_fail` |
| Every road blocked | No node reaches any other | `test_blocking_every_road_leaves_every_node_unreachable` |
| Zero-weight roads | Distance 0, ordinary path returned by Dijkstra and A* | `test_zero_weight_roads_give_zero_distance_in_dijkstra_and_astar` |
| Zero-minute road of positive length under A* | The speed bound is unbounded, so the heuristic falls back to 0 and A* equals Dijkstra | `test_astar_with_zero_minute_road_of_positive_length_still_matches_dijkstra` |
| Unit travelling over zero-weight roads | Arrives at the report time, response time 0 | `test_unit_arrives_instantly_over_zero_weight_roads` |
| Incident at the unit's own node | Route is `[node]`, response time 0 | `test_incident_at_the_unit_location_is_reached_in_zero_minutes` |
| Duplicate unit id | `KeyError` when the simulation is built | `test_duplicate_unit_id_is_rejected` |
| Duplicate incident id | `KeyError` on the second `report` | `test_duplicate_incident_id_is_rejected` |
| Duplicate node id | `KeyError`; the original coordinates are kept | `test_duplicate_node_id_is_rejected_and_keeps_the_original_coordinates` |
| Duplicate heap item | `KeyError`; the original key is kept | `test_duplicate_heap_item_is_rejected` |
| Duplicate road | The later call replaces the travel time; still one road | `test_duplicate_road_replaces_the_travel_time` |
| Duplicate ids in a city file | `KeyError` for nodes on load, for units when the simulation is built | `test_duplicate_ids_in_a_city_file_are_rejected` |
| Duplicate incident ids in a scenario file | `KeyError` when the simulation is built | `test_duplicate_incident_ids_in_a_scenario_file_are_rejected` |
| Unknown source or target node in Dijkstra or A* | `KeyError` | `test_routing_from_or_to_an_unknown_node_raises_key_error` |
| Unknown source with no target in Dijkstra | `KeyError` | `test_dijkstra_from_an_unknown_node_without_target_raises_key_error` |
| Blocking, clearing, reweighting or reading a missing road or node | `KeyError` | `test_graph_operations_on_a_missing_road_or_node_raise_key_error` |
| Scheduling a road event on a missing road | `KeyError` at scheduling time | `test_scheduling_road_changes_on_a_missing_road_raises_key_error` |
| Cancelling or escalating an unknown incident | `KeyError` at scheduling time | `test_cancelling_or_escalating_an_unknown_incident_raises_key_error` |
| Scenario file events that name an unknown incident or road | `KeyError` when the simulation is built | `test_scenario_file_events_for_unknown_incident_or_road_fail_when_built` |
| Unit, depot or incident at an unknown node | `KeyError` | `test_unit_depot_or_incident_at_an_unknown_node_is_rejected` |
| City file with an unknown depot or road end | `KeyError` | `test_city_file_with_a_depot_or_road_at_an_unknown_node_is_rejected` |
| Severity out of range (not 1 to 5) | `ValueError` | `test_severity_out_of_range_is_rejected` |
| Severity that is not an integer (string, float, `None`, bool) | `ValueError` | `test_severity_that_is_not_an_integer_is_rejected_with_value_error` |
| Severity at the bounds 1 and 5 | Accepted | `test_severity_bounds_one_and_five_are_accepted` |
| Escalating to an out-of-range severity | `ValueError` at scheduling time | `test_escalating_to_an_out_of_range_severity_is_rejected_at_scheduling_time` |
| Out-of-range severity in a scenario file | `ValueError` on load | `test_scenario_file_with_out_of_range_severity_is_rejected` |
| Unknown incident or unit kind | `ValueError` | `test_unknown_incident_or_unit_kind_is_rejected` |
| Unknown policy, event action, or an event missing its minutes or severity | `ValueError` | `test_unknown_policy_and_unknown_event_actions_are_rejected` |
| Unknown strategy name on the command line | Usage error, exit code 2 | `test_unknown_strategy_name_exits_with_a_usage_error` |
| `BatchedOptimal` with a batch below 1 | `ValueError` | `test_batched_optimal_rejects_a_batch_smaller_than_one` |
| Negative travel time (new road, new weight, reweight event, city file) | `ValueError`; the graph is unchanged | `test_negative_travel_time_is_rejected_everywhere_it_can_enter` |
| Self-loop road (API and city file) | `ValueError` | `test_self_loop_road_is_rejected` |
| Many events at the same time stamp | Applied in the order they were scheduled, never by id; all of them before the dispatcher runs | `test_simultaneous_events_run_in_the_order_they_were_scheduled_not_by_id` |
| Block then clear (or clear then block) at one instant | The later scheduled event wins | `test_same_instant_block_then_clear_leaves_the_road_open`, `test_same_instant_clear_then_block_leaves_the_road_blocked` |
| Many incidents reported together | Dispatched by urgency, then report time, then id | `test_many_incidents_reported_together_are_dispatched_by_urgency_then_id` |
| Incident reported at the instant a road blocks | Every event at one time stamp is applied before the dispatcher runs, so in either scheduling order dispatch already sees the blocked road: the incident is cut off, not dispatched | `test_incident_reported_at_the_instant_a_road_blocks_sees_the_blocked_road` |
| Cancel at the exact moment the unit arrives (cancel scheduled first) | Cancel wins: the unit stops at the node and is free; counted cancelled only | `test_cancelling_at_the_exact_moment_the_unit_arrives_frees_the_unit_at_the_node` |
| Cancel at the exact moment the unit arrives (arrival scheduled first) | The unit is on scene first, then is freed at once; counted cancelled only, not served | `test_cancelling_the_instant_after_arrival_frees_the_unit_and_counts_once` |
| Cancel before the incident is reported | The incident is never queued or dispatched; counted cancelled | `test_cancelling_before_the_incident_is_reported_keeps_it_out_of_the_queue` |
| Cancel twice, or after resolution | No effect | `test_cancelling_twice_or_after_resolution_changes_nothing` |
| Cancel one of two incidents reported at the same time | The other is served normally | `test_cancelling_one_of_two_incidents_reported_at_the_same_time_serves_the_other` |
| Escalate before the report | Severity changes; the incident is reported with the new one | `test_escalating_before_the_report_changes_the_severity_the_incident_arrives_with` |
| Escalate a resolved or cancelled incident | Ignored, nothing logged | `test_escalating_a_resolved_or_cancelled_incident_is_ignored` |
| Escalate a cut-off incident | Severity and queue position update; it is dispatched first once the zone reconnects | `test_escalating_a_cut_off_incident_updates_it_and_it_is_served_once_reconnected` |
| Escalate a cut-off incident that stays cut off | Stays `cut_off` with the new severity | `test_escalating_a_cut_off_incident_leaves_it_cut_off_while_the_road_stays_blocked` |
| Road blocked as the unit reaches its end node | The arrival still happens at that instant; the incident is served | `test_blocking_a_road_at_the_exact_moment_the_unit_reaches_its_end_node` |
| Next road blocked while the unit stands at an intermediate node | The unit stops there and becomes free; the incident returns to the queue and, if now unreachable, is cut off | `test_blocking_the_next_road_when_the_unit_is_at_an_intermediate_node_stops_it_there` |
| Block and clear of one road at the same instant under a moving unit | The unit turns back, then re-plans over the reopened road; the incident is still served | `test_block_and_clear_of_the_same_road_at_the_same_instant_under_a_moving_unit` |
| Road reweighted to 0 under a moving unit | The trip is re-planned and arrives sooner | `test_reweighting_a_road_to_zero_under_a_moving_unit_shortens_the_trip` |
| Return policy with every depot unreachable | The unit stays where it resolved the incident, idle; no `returning` log | `test_return_policy_with_every_depot_unreachable_leaves_the_unit_where_it_is` |
| Return policy with no depots | Same: the unit stays on scene | `test_return_policy_with_no_depots_at_all_leaves_the_unit_where_it_is` |
| Return trip cut off by a road block | The unit stops at its next node and is free there | `test_return_policy_unit_cut_off_on_its_way_home_stops_and_is_free` |
| Return policy for a unit already at a depot | No trip is started | `test_return_policy_does_nothing_for_a_unit_already_at_a_depot` |
| Incident reported while a unit is returning | The unit is routed from the next node it will reach, not one it has already passed | `test_redirecting_a_returning_unit_routes_it_from_the_next_node_it_reaches` |
| Empty scenario file | Runs to an empty summary, exit code 0 | `test_empty_scenario_file_runs_to_an_empty_summary` |
| City file with no units | Runs; every incident is unserved | `test_city_file_with_no_units_runs_and_leaves_incidents_unserved` |
| Missing or unreadable input file on the command line | Exits non-zero with `drcs: cannot access <file>: <reason>`, no traceback | `test_simulating_with_a_missing_file_exits_with_a_message_naming_the_file` |
| Malformed JSON input file | `json.JSONDecodeError`, a `ValueError` | `test_simulating_a_malformed_json_file_raises_value_error` |
| `compare` with only one of `--city` and `--scenario` | Exits with a message | `test_compare_with_only_one_of_city_and_scenario_exits_with_a_message` |
| City of size below 2 | `ValueError` | `test_generating_a_city_smaller_than_two_by_two_is_rejected` |

## Invariant tests

`tests/test_invariants.py` runs 25 seeded generated scenarios (cities of side 4 to 7, 14 to 21 incidents, road blocks, clearings and slowdowns, 3 escalations and 3 cancellations). The 25 seeds cycle through all 12 combinations of strategy (`priority-greedy`, `nearest-unit`, `batched-optimal`), router (Dijkstra, A*) and policy (`stay`, `return`). Only the public `SimResult` is inspected. For every run:

- every incident that a unit reached was reached by a unit of the same kind, and its route ends at the incident;
- `reported_at <= dispatched_at <= arrived_at`;
- `resolved_at - arrived_at == service_minutes` for resolved incidents;
- no unit serves two incidents with overlapping `[dispatched_at, resolved_at]` intervals;
- consecutive nodes of every incident route are joined by a road;
- `served + unserved + cancelled` equals the number of incidents, and no count is negative;
- a `cut_off` incident was never reached, has no unit and was never resolved.

A final test checks that the scenarios actually produce resolved and cancelled incidents and `dispatched`, `rerouted`, `escalated` and `returned` events, so the invariants cannot pass vacuously.

## Determinism test

`tests/test_determinism.py` runs `python -m drcs` as a subprocess for `demo` and for `simulate` on `examples/city-10.json` with `examples/flood-10.json` (plus variants with the `return` policy, A* and the batched-optimal strategy). Each command runs twice under `PYTHONHASHSEED=1` and twice under `PYTHONHASHSEED=2`, and all four standard outputs must be byte-identical. String hashes differ between hash seeds, so any iteration over a `set` or hash-ordered `dict` that leaks into the output fails this test.
