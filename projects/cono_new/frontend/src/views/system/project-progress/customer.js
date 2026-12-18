export const customerLabel = (row) => {
  if (!row) return '未关联客户'
  if (row.customer_name) return row.customer_name
  if (row.customer_id) return `客户 #${row.customer_id}`
  return '未关联客户'
}
