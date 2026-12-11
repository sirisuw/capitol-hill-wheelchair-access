# ArcGIS Pro workflow

The [notebook](capitol_hill_access.ipynb) turns the repository's SQLite results and graph exports into an ArcGIS Pro map.

1. From the repository root, install the [build requirements](../requirements.txt) and run `python scripts/build.py`. This creates `build/capitol_hill.sqlite` and refreshes the graph and results exports in `docs/assets/js/`.
2. Open or create an ArcGIS Pro project containing a map named **Map**. Use **Insert → New Notebook ▼ → Add and Open Notebook** to load the notebook. It uses the project's default file geodatabase.
3. Set `repo_dir` in Cell 1 to your local repository path. Run Cells 1 and 2. On the map, right-click **Crossing evidence** and choose **Zoom To Layer**.
4. Run Cells 3–6 to create the grade, inventory, and route layers and apply the symbology. Use **Zoom To Layer** on **Station routes** to include the library alignment. Save the ArcGIS Pro project.

| Output | Geometry | Snapshot count |
|---|---|---:|
| `crossing_evidence` | Line | 40 crossing ways |
| `estimated_grade_links` | Line | 780 non-crossing links |
| `curb_ramp_candidates` | Point | 43 distinct inventory records |
| `station_routes` | Line | 3 routes |

All outputs use NAD83 / UTM zone 10N (EPSG:26910). Running the notebook again reuses existing feature classes. Use a fresh default geodatabase when switching snapshots. The desktop workflow was tested with ArcGIS Pro 3.7. The portable build checks SQL and the web outputs with no ArcGIS Pro installation.

The grade classes are bands for a street-grade proxy. The curb matches are candidates for review, and the library alignment is illustrative. See the [case study](../content/case-study.md) and [SQL methods](../content/sql.md).

## Export the two-panel layout

The layout puts labeled station routes next to the estimated street-grade map at the same scale. To reproduce it, save the ArcGIS project after running all cells. From the ArcGIS Pro Python Command Prompt, run the script with the project and output image paths.

```sh
python arcgis/build_layout.py "path/to/project.aprx" "path/to/route-and-grade.png"
```

Add `--project-copy "path/to/new-project.aprx"` to keep the editable layout **Capitol Hill routes and grades** in a new project.
