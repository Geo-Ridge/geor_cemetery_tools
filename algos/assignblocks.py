"""
Cemetery Tools Plugin - Assign Block IDs Algorithm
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
Assign sequential block IDs to cemetery grid polygons using serpentine ordering along columns based on col_index and row_index fields.

Prerequisite: First create a grid using QGIS "Create Grid" tool (Vector → Research Tools → Create Grid).
The grid must be polygon type and will automatically have col_index and row_index fields.

Usage:
1. Select the grid layer created by "Create Grid" tool
2. Set Column Field = col_index, Row Field = row_index
3. Set Anchor Column/Row to match actual col_index/row_index values in your grid
4. Set Anchor ID to starting block number
5. Check 'Modify in-place' to update layer, or leave unchecked for new layer
6. Run - block_id field is added with sequential IDs in zigzag pattern along columns
        """.strip())

    def helpString(self):
        return self.tr("""
Assign sequential block IDs to cemetery grid polygons based on col_index and row_index fields.

Prerequisites:
- First create a grid using QGIS "Create Grid" tool (Vector → Research Tools → Create Grid)
- Grid type must be "Rectangle (Polygon)" - this automatically creates col_index and row_index fields
- Load the resulting grid layer before running this algorithm

Numbering method (serpentine/boustrophedon):
1. Blocks are grouped by col_index (columns), then sorted by row_index within each column
2. Every other column is reversed to create continuous zigzag numbering along columns

Step-by-step usage:
1. Create grid with "Create Grid" tool, select the output layer as "Input Layer"
2. Set "Column Field" to col_index, "Row Field" to row_index (pre-filled by default)
3. Set "Anchor Column" and "Anchor Row" to match actual col_index/row_index values in your grid
4. Set "Anchor ID" to the block ID number for the anchor position (IDs increment sequentially from here)
5. Check "Modify in-place" to update the input layer, or uncheck to create a new output layer
6. Run the algorithm - a block_id field will be added with assigned sequential IDs along columns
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

        # Group by col_index (columns), then sort by row_index within each column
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

        base_id = anchor_id_val - target_idx

        block_field = "block_id"
        block_idx = layer.fields().indexFromName(block_field)
        if block_idx == -1:
            layer.dataProvider().addAttributes([QgsField(block_field, QVariant.LongLong)])
            layer.updateFields()
            block_idx = layer.fields().indexFromName(block_field)

        if inplace:
            layer.startEditing()
            for i, (fid, col, row) in enumerate(features):
                layer.changeAttributeValue(fid, block_idx, base_id + i)
            layer.commitChanges()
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
            mem_layer.updateExtents()

            return {self.OUTPUT_LAYER: mem_layer}

    def icon(self):
        import os
        from qgis.PyQt.QtGui import QIcon
        icon_path = os.path.join(os.path.dirname(__file__), "..", "icon.svg")
        return QIcon(icon_path)