"""
Cemetery Tools Plugin - Assign Block IDs Algorithm
Compatible with QGIS 3.40+
"""
from qgis.PyQt.QtCore import QCoreApplication, QVariant
from qgis.core import (
    edit,
    QgsProcessingAlgorithm,
    QgsProcessingParameterVectorLayer,
    QgsProcessingParameterField,
    QgsProcessingParameterNumber,
    QgsProcessingParameterBoolean,
    QgsProcessingParameterVectorDestination,
    QgsFeature,
    QgsField,
    QgsVectorLayer,
)
import processing


class AssignBlockIdsAlgorithm(QgsProcessingAlgorithm):

    INPUT_LAYER = "INPUT_LAYER"
    COLUMN_FIELD = "COLUMN_FIELD"
    ROW_FIELD = "ROW_FIELD"
    ANCHOR_COLUMN = "ANCHOR_COLUMN"
    ANCHOR_ROW = "ANCHOR_ROW"
    ANCHOR_ID = "ANCHOR_ID"
    OUTPUT_MODE = "OUTPUT_MODE"
    OUTPUT_LAYER = "OUTPUT_LAYER"

    def tr(self, string):
        return QCoreApplication.translate("AssignBlockIdsAlgorithm", string)

    def createInstance(self):
        return AssignBlockIdsAlgorithm()

    def name(self):
        return "assignblockids"

    def displayName(self):
        return self.tr("Assign Block IDs")

    def group(self):
        return self.tr("Cemetery Tools")

    def groupId(self):
        return "cemeterytools"

    def shortHelpString(self):
        return self.tr("""
Assign sequential block IDs to cemetery grid polygons using serpentine ordering based on col_index and row_index fields.

Prerequisite: First create a grid using QGIS "Create Grid" tool (Vector → Research Tools → Create Grid).
The grid must be polygon type and will automatically have col_index and row_index fields.

Usage:
1. Select the grid layer created by "Create Grid" tool
2. Set Column Field = col_index, Row Field = row_index
3. Set Anchor Column/Row to starting grid position, Anchor ID to starting number
4. Check 'Modify in-place' to update layer, or leave unchecked for new layer
5. Run - block_id field is added with sequential IDs in zigzag pattern
        """.strip())

    def helpString(self):
        return self.tr("""
Assign sequential block IDs to cemetery grid polygons based on col_index and row_index fields.

Prerequisites:
- First create a grid using QGIS "Create Grid" tool (Vector → Research Tools → Create Grid)
- Grid type must be "Rectangle (Polygon)" - this automatically creates col_index and row_index fields
- Load the resulting grid layer before running this algorithm

Numbering method (serpentine/boustrophedon):
1. Blocks are grouped into rows using their polygon centroid Y coordinate (supports rotated grids)
2. Each row is sorted left-to-right by polygon centroid X coordinate
3. Every other row is reversed to create continuous zigzag numbering

Step-by-step usage:
1. Create grid with "Create Grid" tool, select the output layer as "Input Layer"
2. Set "Column Field" to col_index, "Row Field" to row_index (pre-filled by default)
3. Set "Anchor Column" and "Anchor Row" to the grid position where numbering starts
4. Set "Anchor ID" to the block ID number for the anchor position (IDs increment sequentially from here)
5. Check "Modify in-place" to update the input layer, or uncheck to create a new output layer
6. Run the algorithm - a block_id field will be added with assigned sequential IDs
        """)

    def initAlgorithm(self, config=None):
        self.addParameter(
            QgsProcessingParameterVectorLayer(
                self.INPUT_LAYER,
                self.tr("Input Layer"),
            )
        )

        self.addParameter(
            QgsProcessingParameterField(
                self.COLUMN_FIELD,
                self.tr("Column Field"),
                parentLayerParameterName=self.INPUT_LAYER,
            )
        )

        self.addParameter(
            QgsProcessingParameterField(
                self.ROW_FIELD,
                self.tr("Row Field"),
                parentLayerParameterName=self.INPUT_LAYER,
            )
        )

        self.addParameter(
            QgsProcessingParameterNumber(
                self.ANCHOR_COLUMN,
                self.tr("Anchor Column"),
            )
        )

        self.addParameter(
            QgsProcessingParameterNumber(
                self.ANCHOR_ROW,
                self.tr("Anchor Row"),
            )
        )

        self.addParameter(
            QgsProcessingParameterNumber(
                self.ANCHOR_ID,
                self.tr("Anchor ID"),
            )
        )

        self.addParameter(
            QgsProcessingParameterBoolean(
                self.OUTPUT_MODE,
                self.tr("Modify in-place"),
            )
        )

        self.addParameter(
            QgsProcessingParameterVectorDestination(
                self.OUTPUT_LAYER,
                self.tr("Output Layer"),
            )
        )

    def processAlgorithm(self, parameters, context, feedback):
        layer = self.parameterAsVectorLayer(parameters, self.INPUT_LAYER, context)
        if layer is None:
            raise Exception('Input layer not provided or could not be loaded')

        col_field = self.parameterAsString(parameters, self.COLUMN_FIELD, context)
        row_field = self.parameterAsString(parameters, self.ROW_FIELD, context)
        anchor_col = self.parameterAsInt(parameters, self.ANCHOR_COLUMN, context)
        anchor_row = self.parameterAsInt(parameters, self.ANCHOR_ROW, context)
        anchor_id_val = self.parameterAsInt(parameters, self.ANCHOR_ID, context)
        inplace = self.parameterAsBool(parameters, self.OUTPUT_MODE, context)
        output_path = self.parameterAsOutputLayer(parameters, self.OUTPUT_LAYER, context)

        layer_fields = layer.fields()
        col_idx = layer_fields.indexFromName(col_field)
        row_idx = layer_fields.indexFromName(row_field)

        if col_idx == -1:
            raise Exception(f"Column field '{col_field}' not found in input layer")
        if row_idx == -1:
            raise Exception(f"Row field '{row_field}' not found in input layer")

        # Collect features with geometry centroids to support rotated grids
        raw_features = []
        for f in layer.getFeatures():
            col_val = f.attribute(col_field)
            row_val = f.attribute(row_field)
            geom = f.geometry()
            if col_val is None or row_val is None or geom is None:
                continue
            centroid = geom.centroid().asPoint()
            raw_features.append({
                'fid': f.id(),
                'col': int(col_val),
                'row': int(row_val),
                'x': centroid.x(),
                'y': centroid.y()
            })

        # Group by rows using y coordinate (tolerance based on smallest y‑spacing)
        # Determine tolerance as half of the minimum y‑distance between distinct rows
        y_vals = sorted({feat['y'] for feat in raw_features})
        y_spacing = min([abs(y_vals[i] - y_vals[i - 1]) for i in range(1, len(y_vals))] or [1])
        tolerance = y_spacing / 2.0

        rows = []  # list of lists, each inner list holds features belonging to the same visual row
        for feat in sorted(raw_features, key=lambda f: f['y']):
            placed = False
            for row in rows:
                if abs(row[0]['y'] - feat['y']) <= tolerance:
                    row.append(feat)
                    placed = True
                    break
            if not placed:
                rows.append([feat])

        # Sort each row left‑to‑right by x, then reverse every other row for serpentine ordering
        for idx, row in enumerate(rows):
            row.sort(key=lambda f: f['x'])
            if idx % 2 == 1:  # reverse every second row (boustrophedon)
                row.reverse()

        # Flatten rows to obtain final ordered list of (fid, col, row)
        features = [(feat['fid'], feat['col'], feat['row']) for row in rows for feat in row]

        # Find the index of the anchor using the original column/row attributes
        target_idx = None
        for i, (fid, col, row) in enumerate(features):
            if col == anchor_col and row == anchor_row:
                target_idx = i
                break

        if target_idx is None:
            raise Exception(f"Anchor position (col={anchor_col}, row={anchor_row}) not found")

        base_id = anchor_id_val - target_idx

        block_field = "block_id"
        block_idx = layer_fields.indexFromName(block_field)
        if block_idx == -1:
            new_field = QgsField(block_field, QVariant.LongLong)
            layer.dataProvider().addAttributes([new_field])
            layer.updateFields()
            layer_fields = layer.fields()
            block_idx = layer_fields.indexFromName(block_field)

        if inplace:
            fids_to_update = {}
            for i, (fid, col, row) in enumerate(features):
                fids_to_update[fid] = base_id + i
            with edit(layer):
                for fid, new_id in fids_to_update.items():
                    layer.changeAttributeValue(fid, block_idx, new_id)
            return {self.OUTPUT_LAYER: layer}
        else:
            fields_with_block = layer_fields

            mem_layer = QgsVectorLayer(
                f"Polygon?crs={layer.crs().authid()}",
                "output",
                "memory",
            )
            mem_layer.dataProvider().addAttributes(list(fields_with_block))
            mem_layer.updateFields()

            mem_features = []
            for i, (fid, col, row) in enumerate(features):
                feat = QgsFeature()
                feat.setFields(mem_layer.fields())
                orig = layer.getFeature(fid)
                geom = orig.geometry()
                feat.setGeometry(geom)
                attrs = list(orig.attributes()) + [base_id + i]
                feat.setAttributes(attrs)
                mem_features.append(feat)

                mem_layer.dataProvider().addFeatures(mem_features)
            return {self.OUTPUT_LAYER: mem_layer}
            mem_layer.updateExtents()

            output = processing.run(
                "native:savefeatures",
                {"INPUT": mem_layer, "OUTPUT": output_path if output_path else "memory:"},
                context=context,
                feedback=feedback,
            )

            return {self.OUTPUT_LAYER: output["OUTPUT"]}

    def icon(self):
        import os
        from qgis.PyQt.QtGui import QIcon
        icon_path = os.path.join(os.path.dirname(__file__), "..", "icon.svg")
        return QIcon(icon_path)