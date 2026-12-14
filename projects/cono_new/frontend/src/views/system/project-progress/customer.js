export const customerLabel = (row) => {
  if (!row || !row.customer_id) return '未关联客户'
  return `客户 #${row.customer_id}`
}
