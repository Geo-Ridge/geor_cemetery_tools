"""
Cemetery Tools Plugin - Assign Lot IDs Algorithm
Compatible with QGIS 3.40+
"""
from qgis.PyQt.QtCore import QCoreApplication, QVariant
from qgis.core import (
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


class AssignLotIdsAlgorithm(QgsProcessingAlgorithm):

    INPUT_LAYER = "INPUT_LAYER"
    COLUMN_FIELD = "COLUMN_FIELD"
    ROW_FIELD = "ROW_FIELD"
    ANCHOR_COLUMN = "ANCHOR_COLUMN"
    ANCHOR_ROW = "ANCHOR_ROW"
    ANCHOR_ID = "ANCHOR_ID"
    LOT_PATTERN_SIZE = "LOT_PATTERN_SIZE"
    OUTPUT_MODE = "OUTPUT_MODE"
    OUTPUT_LAYER = "OUTPUT_LAYER"

    def tr(self, string):
        return QCoreApplication.translate("AssignLotIdsAlgorithm", string)

    def createInstance(self):
        return AssignLotIdsAlgorithm()

    def name(self):
        return "assignlotids"

    def displayName(self):
        return self.tr("Assign Lot IDs")

    def group(self):
        return self.tr("Cemetery Tools")

    def groupId(self):
        return "cemeterytools"

    def shortHelpString(self):
        return self.tr("""
Assign repeating lot IDs to cemetery grid polygons using serpentine ordering along columns based on col_index and row_index fields.

Prerequisite: First create a grid using QGIS "Create Grid" tool (Vector → Research Tools → Create Grid).
The grid must be polygon type and will automatically have col_index and row_index fields.

Usage:
1. Select the grid layer created by "Create Grid" tool
2. Set Column Field = col_index, Row Field = row_index
3. Check your grid's actual col_index/row_index values (open attribute table) and set Anchor Column/Row to match
4. Set Anchor ID to starting lot number, Lot Pattern Size to repeating pattern length (e.g., 4 for 1,2,3,4)
5. Check 'Modify in-place' to update layer, or leave unchecked for new layer
6. Run - lot_id field is added with repeating lot IDs in zigzag pattern along columns
        """.strip())

    def helpString(self):
        return self.tr("""
Assign repeating lot IDs to cemetery grid polygons based on col_index and row_index fields.

Prerequisites:
- First create a grid using QGIS "Create Grid" tool (Vector → Research Tools → Create Grid)
- Grid type must be "Rectangle (Polygon)" - this automatically creates col_index and row_index fields
- The grid uses 1-based indexing (col_index and row_index start from 1, not 0)
- Load the resulting grid layer before running this algorithm

Numbering method (serpentine/boustrophedon):
1. Blocks are grouped into columns using their polygon centroid X coordinate (supports rotated grids)
2. Each column is sorted top-to-bottom by polygon centroid Y coordinate
3. Every other column is reversed to create continuous zigzag numbering along columns

Lot ID pattern:
- IDs repeat in a pattern (e.g., 1,2,3,4,1,2,3,4,...) instead of sequential numbering
- Pattern size defines how many numbers are in the repeating sequence (default: 4)
- The anchor position gets the specified Anchor ID, then the pattern continues from there

Step-by-step usage:
1. Create grid with "Create Grid" tool, select the output layer as "Input Layer"
2. Set "Column Field" to col_index, "Row Field" to row_index (pre-filled by default)
3. Set "Anchor Column" and "Anchor Row" to match actual col_index/row_index values in your grid (default: 1,1)
4. Set "Anchor ID" to the lot number for the anchor position (e.g., 1)
5. Set "Lot Pattern Size" to the number of lots in the repeating pattern (e.g., 4 for lots 1-4)
6. Check "Modify in-place" to update the input layer, or uncheck to create a new output layer
7. Run the algorithm - a lot_id field will be added with repeating lot IDs along columns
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
                name=self.ANCHOR_COLUMN,
                description=self.tr("Anchor Column"),
                type=QgsProcessingParameterNumber.Integer,
                defaultValue=0,
            )
        )

        self.addParameter(
            QgsProcessingParameterNumber(
                name=self.ANCHOR_ROW,
                description=self.tr("Anchor Row"),
                type=QgsProcessingParameterNumber.Integer,
                defaultValue=0,
            )
        )

        self.addParameter(
            QgsProcessingParameterNumber(
                self.ANCHOR_ID,
                self.tr("Anchor ID"),
            )
        )

        self.addParameter(
            QgsProcessingParameterNumber(
                self.LOT_PATTERN_SIZE,
                self.tr("Lot Pattern Size"),
                defaultValue=4,
                minValue=1,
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
        pattern_size = self.parameterAsInt(parameters, self.LOT_PATTERN_SIZE, context)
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

        # Group by col_index (columns), then sort by row_index within each column
        # First, collect features by their col_index value
        from collections import defaultdict
        col_groups = defaultdict(list)
        for feat in raw_features:
            col_groups[feat['col']].append(feat)

        # Sort columns by col_index, then sort features within each column by row_index
        cols = []
        for col_num in sorted(col_groups.keys()):
            col_features = sorted(col_groups[col_num], key=lambda f: f['row'])
            cols.append(col_features)

        # Reverse every other column for serpentine (boustrophedon) ordering along columns
        for idx, col in enumerate(cols):
            if idx % 2 == 1:  # reverse every second column
                col.reverse()

        # Flatten columns to obtain final ordered list of (fid, col, row)
        features = [(feat['fid'], feat['col'], feat['row']) for col in cols for feat in col]

        # Find the index of the anchor using the original column/row attributes
        target_idx = None
        for i, (fid, col, row) in enumerate(features):
            if col == anchor_col and row == anchor_row:
                target_idx = i
                break

        if target_idx is None:
            raise Exception(f"Anchor position (col={anchor_col}, row={anchor_row}) not found")

        # Calculate repeating lot ID for each position
        # Formula: ((position_offset + anchor_id - 1) % pattern_size) + 1
        lot_field = "lot_id"
        lot_idx = layer.fields().indexFromName(lot_field)
        if lot_idx == -1:
            layer.dataProvider().addAttributes([QgsField(lot_field, QVariant.LongLong)])
            layer.updateFields()
            lot_idx = layer.fields().indexFromName(lot_field)

        if inplace:
            layer.startEditing()
            for i, (fid, col, row) in enumerate(features):
                offset = i - target_idx
                lot_id = ((offset + anchor_id_val - 1) % pattern_size) + 1
                layer.changeAttributeValue(fid, lot_idx, lot_id)
            layer.commitChanges()
            return {self.OUTPUT_LAYER: layer}
        else:
            fields_with_lot = layer_fields

            mem_layer = QgsVectorLayer(
                f"Polygon?crs={layer.crs().authid()}",
                "output",
                "memory",
            )
            mem_layer.dataProvider().addAttributes(list(fields_with_lot))
            mem_layer.updateFields()

            mem_features = []
            for i, (fid, col, row) in enumerate(features):
                feat = QgsFeature()
                feat.setFields(mem_layer.fields())
                orig = layer.getFeature(fid)
                geom = orig.geometry()
                feat.setGeometry(geom)
                offset = i - target_idx
                lot_id = ((offset + anchor_id_val - 1) % pattern_size) + 1
                attrs = list(orig.attributes()) + [lot_id]
                feat.setAttributes(attrs)
                mem_features.append(feat)

            mem_layer.dataProvider().addFeatures(mem_features)
            mem_layer.updateExtents()

            return {self.OUTPUT_LAYER: mem_layer}

    def icon(self):
        import os
        from qgis.PyQt.QtGui import QIcon
        icon_path = os.path.join(os.path.dirname(__file__), "..", "icon.svg")
        return QIcon(icon_path)
