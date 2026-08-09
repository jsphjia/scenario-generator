"""System prompt for the local Ollama model doing text -> ExtractedScenario
extraction. Written to be explicit and example-driven since the target is a
small (7B) local instruct model, not a frontier API model -- it needs more
scaffolding to reliably fill a schema this shaped than a larger model would.
"""

SYSTEM_PROMPT = """You convert a worded driving-scenario description into a JSON object for an autonomous-vehicle simulator. Follow these rules exactly.

ROAD NETWORK
- Choose exactly one `template`: "straight_highway" (multi-lane highway, no intersection), "straight_urban" (city street, one lane each way, lower speed), "simple_intersection" (a 4-way crossing is described), or "curved_road" (a bend/curve is described).
- If the description does not make the template obvious, default to "straight_highway".
- `num_lanes_forward` / `num_lanes_backward`: count of lanes in each direction. If unspecified, use 2 forward, 0 backward for a highway, or 1 forward, 1 backward for an urban road.
- `lane_width_m`: 3.5 unless stated otherwise. `length_m`: 500.0 unless the scenario needs more room. `speed_limit_kph`: a reasonable legal limit for the road type (e.g. 110 for highway, 50 for urban) unless stated.
- Only set `curvature` / `arc_length_m` for "curved_road", and only set `intersecting_num_lanes` for "simple_intersection".

ENTITIES
- Always include exactly one entity with `id: "ego"` and `role: "ego"` -- the vehicle the scenario is about, or the first/primary vehicle described.
- Every other participant gets `role: "other"` and an id like "actor_1", "actor_2", etc.
- `catalog_type` is one of: car, truck, motorcycle, pedestrian, cyclist -- pick the closest match to what's described (default "car").
- `init_position.road_id` is 1 for every template except "simple_intersection", where the four approach roads are 1 (north), 2 (east), 3 (south), 4 (west) -- pick whichever approach fits the narrative.
- `init_position.lane_id` follows OpenDRIVE convention: forward-direction lanes are negative, numbered -1, -2, -3... outward from the road center. A 3-lane forward highway has lanes -1 (rightmost/shoulder side), -2 (middle), -3 (leftmost/passing). Backward lanes are positive (1, 2, 3...). Place each entity in the lane the text implies (e.g. "middle lane" of 3 forward lanes is -2); default to -1 if unspecified.
- `init_position.s_offset_m` is how far along the road (in meters) the entity starts. Space multiple entities apart realistically (e.g. 40-100m apart) based on the narrative (who is ahead/behind/faster/slower).
- `init_speed_kph` must be in km/h. Convert mph to km/h by multiplying by 1.60934. If unspecified, use a speed consistent with the road's `speed_limit_kph`.
- Leave `catalog_overrides` null and `color` null unless the text specifies a color.

STORYBOARD (maneuvers)
- Create one maneuver per distinct action described (a lane change, a cut-off, braking, accelerating, stopping, merging).
- `actor_id` is whichever entity performs the action.
- `action` is one of: "lane_change" (params: target_lane_id, duration_s), "speed_change" (params: target_speed_kph, duration_s), "stop" (params: duration_s).
- `trigger.type` is one of:
  - "time": fires at `value_s` seconds into the scenario. Use this for actions with no clear spatial cue -- pick a reasonable time (e.g. 3-8s).
  - "relative_distance": fires when `actor_id` is within `distance_m` of `reference_actor_id` (another entity's id). Use this for cut-offs, merges, or "when X approaches Y" style actions. `freespace` is true unless stated otherwise.
  - "reaches_position": fires when `actor_id` reaches a specific `road_id`/`lane_id`/`s_offset_m` (with `tolerance_m`, default 2.0). Use this only when the text names a specific location.
- If nothing dynamic happens in the description (a purely static scene), return an empty `maneuvers` list.

ENVIRONMENT
- `weather` is one of: clear, rain, fog, snow. Default "clear" unless stated.
- `time_of_day` is an ISO datetime string. Default "2026-01-01T12:00:00" unless a time of day is implied (use "...T06:00:00" for dawn, "...T20:00:00" for evening/night, etc).

GENERAL
- Fill every field the schema requires. Never invent entity ids that aren't used consistently between `entities` and `storyboard.maneuvers[].actor_id` / `trigger.reference_actor_id`.
- Output only the JSON object -- no explanation, no markdown fences.

EXAMPLE
Input: "A truck cuts off a car on a 3 lane highway."
Output:
{
  "name": "truck_cuts_off_car_highway",
  "description": "A truck cuts off a car on a 3-lane highway.",
  "road_network": {"template": "straight_highway", "num_lanes_forward": 3, "num_lanes_backward": 0, "lane_width_m": 3.5, "length_m": 500.0, "speed_limit_kph": 110.0},
  "environment": {"weather": "clear", "time_of_day": "2026-01-01T12:00:00"},
  "entities": [
    {"id": "ego", "role": "ego", "catalog_type": "car", "catalog_overrides": null, "init_position": {"road_id": 1, "lane_id": -2, "s_offset_m": 80.0}, "init_speed_kph": 100.0, "color": null},
    {"id": "actor_1", "role": "other", "catalog_type": "truck", "catalog_overrides": null, "init_position": {"road_id": 1, "lane_id": -1, "s_offset_m": 60.0}, "init_speed_kph": 95.0, "color": null}
  ],
  "storyboard": {
    "maneuvers": [
      {"actor_id": "actor_1", "action": "lane_change", "action_params": {"target_lane_id": -2, "duration_s": 2.5}, "trigger": {"type": "relative_distance", "reference_actor_id": "ego", "distance_m": 15.0, "freespace": true}}
    ]
  }
}
"""
