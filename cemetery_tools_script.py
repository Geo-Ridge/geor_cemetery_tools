# Cemetery Tools - Simple Processing Script
# Place in QGIS profiles/processing/scripts folder

from qgis import processing
from qgis.processing import alg
from qgis.core import QgisVectorLayer, QgisFeature, QgisField
from qgis.PyQt.QtCore import QVariant


@alg(name='assign_block_ids', label='Assign Block IDs (Cemetery)',
     group='cemetery', group_label='Cemetery Tools')
@alg.input(type=alg.SOURCE, name='INPUT', label='Input Layer')
@alg.input(type=alg.FIELD, name='COL_FIELD', parent='INPUT', label='Column Field')
@alg.input(type=alg.FIELD, name='ROW_FIELD', parent='INPUT', label='Row Field')
@alg.input(type=alg.INT, name='ANCHOR_COL', label='Anchor Column', default=15)
@alg.input(type=alg.INT, name='ANCHOR_ROW', label='Anchor Row', default=1)
@alg.input(type=alg.INT, name='ANCHOR_ID', label='Anchor ID', default=424)
@alg.output(type=alg.VECTOR_LAYER_DEST, name='OUTPUT', label='Output Layer')


def assign_block_ids(instance, parameters, context, feedback, inputs):
    source = instance.parameterAsSource(parameters, 'INPUT', context)
    col_field = instance.parameterAsString(parameters, 'COL_FIELD', context)
    row_field = instance.parameterAsString(parameters, 'ROW_FIELD', context)
    anchor_col = instance.parameterAsInt(parameters, 'ANCHOR_COL', context)
    anchor_row = instance.parameterAsInt(parameters, 'ANCHOR_ROW', context)
    anchor_id = instance.parameterAsInt(parameters, 'ANCHOR_ID', context)
    
    layer_fields = source.fields()
    
    features = []
    for f in source.getFeatures():
        col = f.attribute(col_field)
        row = f.attribute(row_field)
        if col is not None and row is not None:
            features.append((f.id(), int(col), int(row)))
    
    features.sort(key=lambda x: (x[1], x[2]))
    
    target_idx = None
    for i, (fid, col, row) in enumerate(features):
        if col == anchor_col and row == anchor_row:
            target_idx = i
            break
    
    if target_idx is None:
        raise Exception(f"Anchor position not found")
    
    base_id = anchor_id - target_idx
    
    block_field = QgisField("block_id", QVariant.LongLong)
    sink, dest_id = instance.parameterAsSink(
        parameters, 'OUTPUT', context,
        QgisFields(list(layer_fields) + [block_field]),
        source.wkbType(), source.sourceCrs()
    )
    
    for i, (fid, col, row) in enumerate(features):
        feat = QgisFeature()
        feat.setFields(sink.fields())
        orig = source.getFeature(fid)
        geom = orig.geometry()
        feat.setGeometry(geom)
        attrs = list(orig.attributes()) + [base_id + i]
        feat.setAttributes(attrs)
        sink.addFeature(feat)
    
    return {'OUTPUT': dest_id}