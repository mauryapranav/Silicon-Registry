export function selection(value) {
  return [...new Set((value || '').split(',').filter(id => /^(machine|component):[1-9][0-9]{0,14}$/.test(id)))].slice(0, 3);
}
export function toggleSelection(value, id) {
  const ids = selection(value);
  return ids.includes(id) ? ids.filter(item => item !== id).join(',') : selection([...ids, id].join(',')).join(',');
}
export function slug(value) {
  return value.toLowerCase().normalize('NFKD').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'hardware';
}
export function pageNumber(value) {
  return /^[1-9][0-9]{0,5}$/.test(value || '') ? Number(value) : 1;
}
