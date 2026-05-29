# Quick Start

1. **Load data** – Use the toolbar button *Load Cemetery* to open a shapefile or GeoPackage containing cemetery plots.
2. **Edit plots** – Select a plot and click *Edit Plot*. The edit dialog lets you modify geometry, add attributes (e.g., owner, status) and save changes.
3. **Generate reports** – Choose *Report → Cemetery Summary* to create a PDF or CSV summary of the selected area, including the number of graves, occupied/unoccupied status, and surface area.
4. **Export** – Use *Export → Export Selected* to write the edited layer to a new file (Shapefile, GeoPackage, or CSV).

## Assign Block IDs

This algorithm assigns sequential block IDs to a cemetery grid based on `col_index` and `row_index` fields.

### How it works

1. **Input** – Select a polygon layer containing cemetery grid blocks with `col_index` and `row_index` fields.
2. **Ordering** – Features are ordered using a serpentine (boustrophedon) pattern along columns:
   - Columns are detected by grouping features based on their centroid X coordinates
   - Within each column, features are sorted top-to-bottom by Y coordinate
   - Every other column is reversed to create a zigzag ordering pattern along columns
3. **Anchor position** – Specify an anchor column, anchor row, and anchor ID to control where numbering starts. The algorithm finds the feature matching the anchor's col_index and row_index, then assigns sequential IDs relative to that position.
4. **Output** – A new `block_id` field is created (or updated) with sequential integer values.

### Parameters

| Parameter | Description |
|-----------|-------------|
| Input Layer | Polygon layer containing cemetery blocks |
| Column Field | Field containing column index (col_index) |
| Row Field | Field containing row index (row_index) |
| Anchor Column | Column index of the starting position |
| Anchor Row | Row index of the starting position |
| Anchor ID | Block ID value to assign at the anchor position |
| Modify in-place | If checked, modifies the input layer; otherwise creates a new layer |

### Tips
- Enable *Snapping* (Project → Snapping Options) for accurate plot editing.
- Use the *Filter* panel to show only graves with a specific status.
- The algorithm uses geometry centroids, so it works correctly with rotated grids.
