export function invoiceTotal(items) { return items.reduce((n, x) => n + x.amount, 0); }
