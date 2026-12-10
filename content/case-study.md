# Unverified Ground

Siri Suwannatee · Wheelchair access, spatial SQL, and cartography · December 2026

This study asks what the available data can tell a wheelchair user about routes from Capitol Hill Station to nearby destinations. Curb transitions, running slope, cross slope, and surface conditions can each affect whether a person can complete a trip. The current prototype examines crossing records and exposes the remaining gaps in that evidence.

The park has the shortest modeled route of three destinations. That 169 m route crosses Nagle Place at a location mapped as unmarked in OpenStreetMap. Both modeled ends match the same nearby SDOT asset. Requiring a crossing field check excludes the path from the comparison because this project has no field observation for that location.

## Three routes, three kinds of evidence

| Origin and destination | Modeled distance | Evidence in the graph |
|---|---:|---|
| West exit to Seattle Central College | 246 m | Zero modeled crossings. Sidewalk grade is partially estimated. |
| South exit to Cal Anderson Park | 169 m | One modeled crossing. Both ends share a nearby asset candidate. |
| North exit to Capitol Hill Library | About 474 m | Illustrative alignment. Slope and crossing attributes remain unverified. |

The field-check view searches the graph again with unchecked crossings excluded. Sidewalk conditions still require verification. The college endpoint is the mapped entrance approach.

## Reconcile the two inventories

The SQL pipeline derives crossing endpoints from ordered OSM nodes, ranks nearby SDOT assets by distance, and checks whether the two chosen assets are distinct. It also checks for disagreement with OSM kerb tags. Of 40 crossing ways, 31 initially had two nearby ramp assignments at 8 m. Eleven had the same asset at both ends, and one pair conflicted with raised-kerb tags. Another crossing has a contradiction at one matched end. Nineteen remain as distinct ramp candidates without a recorded raised-kerb conflict. Review both the chosen radius and the crossing orientation before treating a candidate match as a usable design record.

## Design decisions

The map keeps the same extent when the crossing rule changes. A quiet basemap leaves room for the three route lines and small crossing ticks. The library path is dashed from origin to destination and labeled illustrative. The route cards carry the same information in text for readers using a small screen or assistive technology.

## Limits

The modeled sidewalk grades use SDOT street-block estimates where a match exists. Cross slope, curb geometry, surfacing, and elevator availability still require verification. The library alignment extends beyond the original corridor model and carries no joined slope estimates. Fieldwork should establish which curb transitions actually serve each crossing and record date, geometry, and condition.
