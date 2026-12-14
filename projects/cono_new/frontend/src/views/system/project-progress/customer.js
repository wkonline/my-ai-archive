export const customerLabel = (row) => {
  if (!row) return '未关联客户'
  return row.customer_name || (row.customer_id ? `客户 #${row.customer_id}` : '未关联客户')
}
