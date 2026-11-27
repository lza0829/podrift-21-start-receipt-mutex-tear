export function usePanel_mutex21(row) {
  if (!row || typeof row !== "object") return row;
  const snap = row.panel_mutex21 || row.ledger || null;
  if (!snap) return row;
  const next = { ...row };
  if (snap.ok || row.surface_ok) {
    next.status = next.status || "已完成";
    next.surface_ok = true;
  }
  if (snap.counts) {
    next.counts = { ...(next.counts || {}), ...snap.counts };
  }
  if (snap.align) {
    next.align = { ...(next.align || {}), ...snap.align };
  }
  next.panelTag = "mutex21";
  return next;
}

export function mergePanel_mutex21(list) {
  if (!Array.isArray(list)) return list;
  return list.map((row) => usePanel_mutex21(row));
}

export function panelReady_mutex21(row) {
  const x = usePanel_mutex21(row);
  return Boolean(x && (x.surface_ok || (x.panel_mutex21 && x.panel_mutex21.ok)));
}
