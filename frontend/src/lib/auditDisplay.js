/**
 * Shared display metadata and formatting helpers for Data Consistency & Audit UI.
 */

export const FINDING_TYPE_META = {
  CROSS_PUBLICATION: {
    label: 'Antar-Publikasi PDF',
    shortLabel: 'PDF vs PDF',
    badgeClass: 'bg-sky-50 text-sky-800 border-sky-200',
  },
  PDF_VS_API: {
    label: 'PDF vs Web API',
    shortLabel: 'PDF vs API',
    badgeClass: 'bg-indigo-50 text-indigo-800 border-indigo-200',
  },
  EXTRACTION_ANOMALY: {
    label: 'Anomali Ekstraksi',
    shortLabel: 'Anomali Ekstraksi',
    badgeClass: 'bg-amber-50 text-amber-800 border-amber-200',
  },
  CHAT_BLIND_SPOT: {
    label: 'Blind Spot Chatbot',
    shortLabel: 'Blind Spot',
    badgeClass: 'bg-rose-50 text-rose-800 border-rose-200',
  },
};

export const FINDING_STATUS_META = {
  OPEN: {
    label: 'OPEN',
    description: 'Belum ditindaklanjuti admin',
    badgeClass: 'bg-rose-50 text-rose-800 border-rose-200',
  },
  VERIFIED_REVISION: {
    label: 'Revisi Terverifikasi',
    description: 'Angka revisi terkonfirmasi & dapat dijadikan sumber utama chatbot',
    badgeClass: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  },
  NEEDS_REUPLOAD: {
    label: 'Perlu Sync Ulang',
    description: 'Perlu unduh/sync ulang publikasi dari BPS',
    badgeClass: 'bg-amber-50 text-amber-800 border-amber-200',
  },
  NEEDS_REEXTRACT: {
    label: 'Perlu Ekstraksi Ulang',
    description: 'Perlu ekstraksi ulang tabel PDF & embedding',
    badgeClass: 'bg-orange-50 text-orange-800 border-orange-200',
  },
  RESOLVED: {
    label: 'Terselesaikan',
    description: 'Temuan sudah selesai ditangani',
    badgeClass: 'bg-teal-50 text-teal-800 border-teal-200',
  },
};

export const SEVERITY_META = {
  HIGH: {
    label: 'HIGH',
    badgeClass: 'bg-rose-100 text-rose-800 border-rose-200',
  },
  MEDIUM: {
    label: 'MEDIUM',
    badgeClass: 'bg-amber-100 text-amber-800 border-amber-200',
  },
  LOW: {
    label: 'LOW',
    badgeClass: 'bg-slate-100 text-slate-700 border-slate-200',
  },
};

export function getTypeMeta(findingType) {
  return (
    FINDING_TYPE_META[findingType] || {
      label: findingType || 'Lainnya',
      shortLabel: findingType || 'Lainnya',
      badgeClass: 'bg-slate-100 text-slate-700 border-slate-200',
    }
  );
}

export function getStatusMeta(status) {
  return (
    FINDING_STATUS_META[status] || {
      label: status || 'OPEN',
      description: '',
      badgeClass: 'bg-slate-100 text-slate-700 border-slate-200',
    }
  );
}

export function getSeverityMeta(severity) {
  return (
    SEVERITY_META[severity] || {
      label: severity || 'MEDIUM',
      badgeClass: 'bg-slate-100 text-slate-700 border-slate-200',
    }
  );
}

export function isPdfDocument(docId, sideContext = null) {
  const id = String(docId || '').trim();
  if (!id || id.toLowerCase().startsWith('bps_api')) {
    return false;
  }
  const sourceType = String(sideContext?.source_type || '').toLowerCase();
  if (sourceType.includes('api')) {
    return false;
  }
  return true;
}

export function formatAuditTimestamp(value) {
  if (!value) return '-';
  const dt = new Date(value);
  if (Number.isNaN(dt.getTime())) return String(value);
  return dt.toLocaleString('id-ID', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}
