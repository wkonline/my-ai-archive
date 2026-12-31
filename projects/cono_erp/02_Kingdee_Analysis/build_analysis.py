# -*- coding: utf-8 -*-
"""Offline report analysis. Reads 01_Kingdee_Reports only; no database access."""
import csv, json, pathlib, collections, hashlib
root=pathlib.Path(__file__).resolve().parents[1]
src=root/'01_Kingdee_Reports'; out=root/'02_Kingdee_Analysis'; mp=root/'03_Data_Mapping'
def one(pattern):
    files=list(src.glob(pattern))
    if len(files)!=1: raise ValueError(f'{pattern}: expected one file, got {len(files)}')
    return files[0]
def readcsv(p):
    with p.open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))
def writecsv(p, fields, rows):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='raise'); w.writeheader(); w.writerows(rows)
d=json.loads(one('*.json').read_text(encoding='utf-8-sig'))
tables={x['schema']+'.'+x['table']:x for x in d['tables']}
cols={k:v for k,v in d['columns'].items()}
def norm(rows): return collections.Counter(tuple((k,'' if v is None else str(v)) for k,v in r.items()) for r in rows)
audit={}
for label,pat,rows in [('Tables','*Tables*.csv',d['tables']),('Columns','*Columns*.csv',[x for v in cols.values() for x in v]),('ForeignKeys','*ForeignKeys*.csv',d['foreign_keys'])]:
    audit[label]={'csv_rows':len(readcsv(one(pat))),'json_rows':len(rows),'identical':norm(readcsv(one(pat)))==norm(rows)}
pk=collections.defaultdict(list); indexes=collections.defaultdict(list)
for x in d['indexes']:
    k=x['schema']+'.'+x['table']; indexes[k].append(x)
    if x['is_primary_key']: pk[k].append((x['key_ordinal'],x['column']))
pk={k:[v for _,v in sorted(a)] for k,a in pk.items()}
fkcols=collections.defaultdict(list)
for x in d['foreign_keys']:
    fkcols[(x['from_schema']+'.'+x['from_table'],x['from_column'])].append(x)
# Scope is a review queue of business objects; classification is provisional.
groups={
'物料':['t_ICItem','t_ICItemCore','t_ICItemBase','t_ICItemMaterial','t_ICItemPlan','t_ICItemDesign','t_ICItemQuality','t_ICItemStandard','t_ICItemCustom','t_MeasureUnit'],
'客户与往来单位':['t_Organization','t_Cust','t_CustEntry','t_ICCustItemInfo','t_CustomerFollowUp'],
'供应商':['t_Supplier','t_Supply','t_SupplyEntry'],
'仓库':['t_Stock','t_StockPlace','t_StockPlaceGroup'],
'采购':['PORequest','PORequestEntry','POOrder','POOrderEntry','POInStock','POInStockEntry'],
'生产':['ICMO','ICMOEntry','ICBOM','ICBOMChild','ICBOMGroup','PPOrder','PPOrderEntry','PPBOM','PPBOMEntry'],
'库存':['ICInventory','ICInvBal','ICInvInitial','ICInvBackup','ICInventoryToDate','ICStockBill','ICStockBillEntry']}
scope={ 'dbo.'+n:g for g,ns in groups.items() for n in ns if 'dbo.'+n in cols}
# Descriptions are proposed destination field semantics for review.
labels={'FBrNo':'核算组织标识','FItemID':'资料内码（含义依表）','FNumber':'编码','FName':'名称','FFullName':'全名','FDeleted':'删除标志','FModifyTime':'修改标记或时间（按类型）','FInterID':'单据内码（限定源表）','FEntryID':'分录标识','FBillNo':'单据编号','FDate':'业务日期','FTranType':'单据类型','FStatus':'状态','FCancellation':'作废标志','FSupplyID':'往来单位标识（目标待核验）','FStockID':'仓库标识（目标待核验）','FUnitID':'单位标识（目标待核验）','FQty':'数量','FPrice':'单价','FAmount':'金额','FBatchNo':'批次','FAuxPropID':'辅助属性标识','FParentID':'父级标识（目标待核验）','FYear':'年度','FPeriod':'期间','FEndQty':'期末数量','FBegQty':'期初数量','FReceive':'收入数量','FSend':'发出数量','FDCStockID':'调入仓库标识（待核验）','FSCStockID':'调出仓库标识（待核验）','FOrderInterID':'来源订单内码候选','FSourceEntryID':'来源分录标识候选','FBOMInterID':'BOM 内码候选'}
fields=['业务范围候选','对象','字段','序号','SQL类型','长度_字节','精度','小数位','可空','主键顺序','声明外键','建议映射含义','映射状态','类型处理']
mapping=[]
for k,g in sorted(scope.items()):
    for c in sorted(cols[k],key=lambda x:x['ordinal']):
        n=c['column']; typ=c['type'].lower()
        fs=fkcols.get((k,n),[])
        label=labels.get(n,'')
        if n=='FItemID' and g in ('生产','采购','库存','物料'): label='物料标识候选' if k not in ('dbo.t_ICItem','dbo.t_ICItemCore','dbo.t_ICItemBase') else '物料内码候选'
        if n=='FItemID' and k=='dbo.t_Stock': label='仓库内码候选'
        if n=='FItemID' and k in ('dbo.t_Organization','dbo.t_Supplier'): label='往来资料内码候选'
        if n in ('FItemID','FBrNo','FStockID','FUnitID','FSupplyID'): label=(label or '')+'，关联需验证'
        handling='rowversion（二进制版本标记，非日期）' if typ in ('timestamp','rowversion') else ('日期时间' if typ in ('datetime','smalldatetime','date','datetime2') else '')
        mapping.append(dict(zip(fields,[g,k,n,c['ordinal'],typ,c['max_length'],c['precision'],c['scale'],c['nullable'],pk.get(k,[]).index(n)+1 if n in pk.get(k,[]) else '', ' | '.join(x['constraint']+' -> '+x['to_schema']+'.'+x['to_table']+'.'+x['to_column'] for x in fs),label,'建议待业务确认' if label else '未映射',handling])))
writecsv(mp/'business_field_mapping.csv',fields,mapping)
allfields=['对象','字段','序号','SQL类型','长度_字节','精度','小数位','可空','主键顺序','类型处理']
allrows=[]
for k,cs in sorted(cols.items()):
    for c in cs:
        n=c['column']; typ=c['type'].lower()
        allrows.append(dict(zip(allfields,[k,n,c['ordinal'],typ,c['max_length'],c['precision'],c['scale'],c['nullable'],pk.get(k,[]).index(n)+1 if n in pk.get(k,[]) else '', 'rowversion' if typ in ('timestamp','rowversion') else ''])))
writecsv(mp/'all_columns.csv',allfields,allrows)
# Declared FK rows are kept as reported. A constraint can in principle have multiple columns.
writecsv(out/'declared_foreign_keys.csv',list(d['foreign_keys'][0])+['evidence'],[dict(x,evidence='报告声明外键') for x in d['foreign_keys']])
writecsv(out/'report_relationship_hints.csv',['type','table','detail','evidence'],[dict(x,evidence='报告候选；未确认') for x in d['relationship_hints']])
# Sample overlap is evidence only for the supplied independent samples.
pairs=[
('ICMOEntry','ICMO',['FInterID'],['FInterID']),
('ICStockBillEntry','ICStockBill',['FInterID'],['FInterID']),
('POOrderEntry','POOrder',['FBrNo','FInterID'],['FBrNo','FInterID']),
('ICInventory','t_ICItem',['FItemID'],['FItemID']),
('ICInventory','t_Stock',['FStockID'],['FItemID']),
('POOrderEntry','t_ICItem',['FItemID'],['FItemID']),
('POOrder','t_Organization',['FSupplyID'],['FItemID']),
]
sample_results=[]
for a,b,ak,bk in pairs:
    ar=d['focus_samples'].get(a,{}).get('rows',[]); br=d['focus_samples'].get(b,{}).get('rows',[])
    def key(r,ks): return tuple(str(r[k]) for k in ks) if all(k in r and r[k] is not None for k in ks) else None
    targets={key(r,bk) for r in br}; targets.discard(None)
    valid=[key(r,ak) for r in ar if key(r,ak) is not None]
    sample_results.append({'来源':'dbo.'+a,'来源字段':','.join(ak),'目标假设':'dbo.'+b,'目标字段':','.join(bk),'来源样本数':len(ar),'目标样本数':len(br),'可比较来源数':len(valid),'命中数':sum(k in targets for k in valid),'结论':'待验证；样本交集不能证明业务关系'})
writecsv(out/'sample_overlap_candidates.csv',list(sample_results[0]),sample_results)
inv=[]
for k,g in sorted(scope.items()):
    t=tables.get(k,{})
    inv.append({'业务范围候选':g,'对象':k,'在表清单':'是' if k in tables else '否，类型待核实','报告精确行数':t.get('exact_rows',''),'列数':len(cols[k]),'声明主键':','.join(pk.get(k,[])),'主键状态':'报告有声明' if k in pk else '报告未见','样本行数':len(d['focus_samples'].get(k.removeprefix('dbo.'),{}).get('rows',[]))})
writecsv(out/'business_object_inventory.csv',list(inv[0]),inv)
extra=set(cols)-set(tables)
badpk=[k for k,cs in pk.items() if any(n not in {c['column'] for c in cols.get(k,[])} for n in cs)]
badfk=[x for x in d['foreign_keys'] if any(x[side+'_column'] not in {c['column'] for c in cols.get(x[side+'_schema']+'.'+x[side+'_table'],[])} for side in ('from','to'))]
status=collections.Counter(t['count_status'] for t in d['tables'])
types=collections.Counter(c['type'] for cs in cols.values() for c in cs)
hashes='\n'.join(f'- {p.name}  SHA-256 {hashlib.sha256(p.read_bytes()).hexdigest()}' for p in sorted(src.glob('*')) if p.is_file() and p.suffix.lower() in ('.csv','.json'))
checks='\n'.join(f"- {k}：CSV {v['csv_rows']} 行，JSON {v['json_rows']} 行，内容一致 {'是' if v['identical'] else '否'}。" for k,v in audit.items())
(out/'01_完整性检查.md').write_text(f'''# 报告完整性检查

## 范围与结论

仅离线读取报告。报告生成时间 {d['generated_at']}，数据库 {d['database']}，服务器 {d['server']}。未连接数据库。

四份报告均可解析。跨格式检查如下。

{checks}

- 表清单 {len(tables)} 个，列元数据对象 {len(cols)} 个，共 {len(allrows)} 列。
- 表清单缺少列元数据 {len(set(tables)-set(cols))} 个。另有 {len(extra)} 个列元数据对象未出现在表清单，报告未提供对象类型，可能包含视图，不能据此认定均为表或视图。完整对象列见 03_Data_Mapping/all_columns.csv。
- 行数统计状态 {dict(status)}。该统计来自报告，未重新查询。
- 索引列记录 {len(d['indexes'])} 条，声明主键对象 {len(pk)} 个；主键字段引用缺失 {len(badpk)} 个对象。
- 声明外键记录 {len(d['foreign_keys'])} 条，端点字段缺失 {len(badfk)} 条。报告未提供约束启用或受信任状态。
- 候选关系 {len(d['relationship_hints'])} 条，样本对象 {len(d['focus_samples'])} 个。样本不是全量数据，空样本不能证明不存在业务。
- timestamp 列 {types.get('timestamp',0)} 个，按 rowversion 二进制版本标记处理。
- 文件格式和跨文件内容一致性可检查。无法离线确认报告是否覆盖数据库全部对象、索引、约束及数据，也无法确认 SQL Server 版本。

## 文件校验值

{hashes}
''',encoding='utf-8')
summary='\n'.join(f"- {g}：{', '.join(n for n in ns if 'dbo.'+n in cols)}。" for g,ns in groups.items())
(out/'02_业务结构分析.md').write_text(f'''# 金蝶业务结构分析

## 分析边界

业务分类为审查范围建议，依据对象名称、报告样本与字段结构，均需业务人员确认。名称相似不构成关联证据。字段明细与类型见 03_Data_Mapping/business_field_mapping.csv，主键仅取报告声明的主键索引。没有声明主键的对象保持空白。

## 业务对象范围

{summary}

- 客户资料归属尚未确认。t_Organization 有样本，t_Cust 报告行数为零；不能由名称或 FBoundAttr 推断客户身份。需要业务字典或授权的后续验证。
- t_ICItem 出现在列元数据中但未列在表清单，对象类型待核实。物料扩展对象之间即使内码相同，也不能据此确认关系。
- POInStock 与 POInStockEntry 报告行数为零；库存单据可能涉及不同业务类型，需单据类型字典确认。
- 库存余额对象的复合主键必须完整保留，批次、仓位、辅助属性、期间等不能省略。具体主键见对象清单。
- FInterID 必须保留源对象范围，不能跨表当全局唯一键。

## 关系证据

declared_foreign_keys.csv 记录报告中的声明外键，可确认结构声明，无法确认业务含义或约束当前有效性。report_relationship_hints.csv 为原报告候选。sample_overlap_candidates.csv 记录独立样本的键值交集，目标只是待验证假设。命中不证明外键或业务归属，未命中也不能排除关联。样本仅做键值比较，未输出原始个人资料。

对主从、物料、仓库、往来单位关系，后续需在获得授权后核对业务字典、完整复合键、组织范围、空值及零值、孤儿记录和单据类型。当前未执行数据库查询。任何未被声明外键覆盖的业务关联均不得作为已确认关系使用。

## 字段映射

business_field_mapping.csv 提供业务范围内逐字段类型、可空性、声明主键和外键及建议语义。建议语义均待确认，未识别字段保留为未映射。all_columns.csv 保留全部报告列元数据。SQL timestamp 按 rowversion 处理，不能转换为日期。SQL 长度沿用报告字节数，nvarchar 的字符容量通常需按字节数除以二，特殊值需单独处理。
''',encoding='utf-8')
print('business objects',len(scope),'business fields',len(mapping),'all columns',len(allrows),'audit',audit,'missing FK endpoints',len(badfk))
# Additional inventories and evidence summaries.
writecsv(out/'objects_without_table_listing.csv',['对象','列数','类型状态'],[
    {'对象':k,'列数':len(cols[k]),'类型状态':'报告未标明，未列入表清单'} for k in sorted(extra)])
writecsv(out/'reported_index_columns.csv',list(d['indexes'][0]),d['indexes'])
scope_fks=[x for x in d['foreign_keys'] if x['from_schema']+'.'+x['from_table'] in scope or x['to_schema']+'.'+x['to_table'] in scope]
writecsv(out/'business_declared_foreign_keys.csv',list(d['foreign_keys'][0])+['evidence'],[dict(x,evidence='报告声明外键') for x in scope_fks])
relrows=[]
for k,g in sorted(scope.items()):
    outgoing=[x for x in scope_fks if x['from_schema']+'.'+x['from_table']==k]
    incoming=[x for x in scope_fks if x['to_schema']+'.'+x['to_table']==k]
    hints=[x for x in d['relationship_hints'] if x['table']==k]
    def edge(x):return x['from_column']+' -> '+x['to_schema']+'.'+x['to_table']+'.'+x['to_column']+' ['+x['constraint']+']'
    relrows.append({'对象':k,'范围候选':g,'声明出向关系':'; '.join(map(edge,outgoing)),'声明入向约束':'; '.join(x['from_schema']+'.'+x['from_table']+'.'+x['from_column']+' -> '+x['to_column']+' ['+x['constraint']+']' for x in incoming),'报告候选条数':len(hints),'候选说明':'; '.join(x['detail'] for x in hints),'证据边界':'仅确认报告中声明的结构；业务语义待确认' if outgoing or incoming else '报告未见声明外键；业务关系未确认'})
writecsv(out/'business_relationship_evidence.csv',list(relrows[0]),relrows)
with (out/'02_业务结构分析.md').open('a',encoding='utf8') as f:
    f.write("""
## 逐对象关系与样本

business_relationship_evidence.csv 列出各对象的声明入向、出向约束及报告候选说明。business_declared_foreign_keys.csv 为涉及业务范围的声明外键。报告中该范围只有一条声明外键，即 dbo.t_StockPlace.FSPGroupID 指向 dbo.t_StockPlaceGroup.FSPGroupID。该结论仅确认报告所载结构声明。

样本比较结果见 sample_overlap_candidates.csv。ICMOEntry 与 ICMO、ICStockBillEntry 与 ICStockBill 的 FInterID 在各自提供的样本中均为 20/20 命中。POOrderEntry 对 POOrder 的 FBrNo、FInterID 为 11/20 命中。以上均为待验证关系。采购单据主键包含 FBrNo，不能只用内码。ICInventory 与物料、仓库样本的交集也仅作线索。样本独立截取，未命中可能是目标样本缺失。样本不足以验证全库参照完整性或业务语义。

objects_without_table_listing.csv 列出未出现在表清单的列元数据对象。reported_index_columns.csv 保留全部索引列记录，报告没有提供全部索引属性。字段映射建议未经业务确认，客户与供应商标识不得直接按同名字段互连。
""")
