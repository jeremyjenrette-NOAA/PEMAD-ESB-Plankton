/**
 * CPICS organism-group labeler: Google Apps Script back end (v2: shared labels, undo, reset).
 * Serves Index.html, reads the image clusters from a Drive folder and keeps an append-only log of label changes
 * in a Google Sheet. Each person keeps their own label on an object: the newest row per (object, labeled_by) is that
 * person's current label (group blank = they removed it), so one person never overwrites another's label, nothing is
 * ever overwritten in the sheet, and every change can be traced. The page does the merging; this file is unchanged
 * by it.
 * Setup: see README.md. To start labeling over: run resetLabels() from the editor (it archives, never deletes).
 */
const CONFIG = {
  DATA_FOLDER_ID: 'PASTE_THE_DRIVE_FOLDER_ID_OF_labeler_data_HERE',  // folder holding manifest.json and clusters/
  SHEET_ID: '',  // leave blank: a sheet "CPICS organism group labels" is created in your Drive on first use
};
const HEAD = ['saved_at', 'action', 'object_id', 'roi_id', 'cruise', 'cluster', 'group', 'group2', 'species',
              'note', 'expert_flag', 'labeled_by', 'changed_by', 'labeled_at', 'account', 'needs_box', 'confidence'];
const SHEET = 'labels';

function doGet() {
  return HtmlService.createHtmlOutputFromFile('Index')
      .setTitle('CPICS organism groups')
      .addMetaTag('viewport', 'width=device-width, initial-scale=1');
}

function folder_() { return DriveApp.getFolderById(CONFIG.DATA_FOLDER_ID); }

function readText_(folder, name) {
  const it = folder.getFilesByName(name);
  if (!it.hasNext()) throw new Error('Missing ' + name + ' in the data folder');
  return it.next().getBlob().getDataAsString();
}

/** manifest.json as text (the page parses it). */
function getManifest() { return readText_(folder_(), 'manifest.json'); }

/** One cluster file (e.g. c0001.json) as text. */
function getCluster(file) {
  if (!/^c\d{4}\.json$/.test(file)) throw new Error('Bad cluster file name');
  const sub = folder_().getFoldersByName('clusters');
  if (!sub.hasNext()) throw new Error('Missing clusters/ folder');
  return readText_(sub.next(), file);
}

/** Email of the signed-in person when Google shares it (same organisation); otherwise blank. */
function whoAmI() {
  try { return Session.getActiveUser().getEmail() || ''; } catch (e) { return ''; }
}

function book_() {
  const props = PropertiesService.getScriptProperties();
  const id = CONFIG.SHEET_ID || props.getProperty('SHEET_ID');
  if (id) return SpreadsheetApp.openById(id);
  const ss = SpreadsheetApp.create('CPICS organism group labels');
  props.setProperty('SHEET_ID', ss.getId());
  return ss;
}

/** Labeling generation. Changes on reset; browsers that see a new value drop their local copy. */
function epoch_() {
  const props = PropertiesService.getScriptProperties();
  let e = props.getProperty('EPOCH');
  if (!e) { e = String(Date.now()); props.setProperty('EPOCH', e); }
  return e;
}

function archive_(ss, sh) {
  const stamp = Utilities.formatDate(new Date(), Session.getScriptTimeZone(), 'yyyyMMdd_HHmmss');
  sh.setName('archive_' + stamp);
}

function sheet_() {
  const ss = book_();
  let sh = ss.getSheetByName(SHEET);
  if (sh && sh.getLastColumn() > 0) {
    const cols = sh.getRange(1, 1, 1, sh.getLastColumn()).getValues()[0].map(String);
    const have = cols.join('|');
    if (cols.length < HEAD.length && have === HEAD.slice(0, cols.length).join('|')) {
      // older v2 sheet without the newer columns (needs_box, confidence): add them and keep every label.
      // Older rows have them blank: no needs-box flag, confidence 1.
      sh.getRange(1, cols.length + 1, 1, HEAD.length - cols.length).setValues([HEAD.slice(cols.length)]);
    } else if (have !== HEAD.join('|')) {
      // a sheet from the first version of the labeler has different columns: archive it and start a new one
      archive_(ss, sh);
      PropertiesService.getScriptProperties().setProperty('EPOCH', String(Date.now()));
      sh = null;
    }
  }
  if (!sh) {
    sh = ss.insertSheet(SHEET, 0);
    sh.appendRow(HEAD);
    sh.setFrozenRows(1);
  }
  return sh;
}

// columns stored as plain text, so Sheets never turns an ID or a timestamp into a number or a date
const TEXT_COLS = ['action', 'object_id', 'roi_id', 'cruise', 'group', 'group2', 'species', 'note', 'labeled_by',
                   'changed_by', 'labeled_at', 'account'];

/**
 * Append label changes. Returns {epoch, last} as JSON text, plus stale: true (nothing written) when the page
 * sends an epoch from before a reset, so labels made before a reset never leak into the new sheet.
 */
function saveLabels(rows, epoch) {
  const lock = LockService.getScriptLock();
  lock.waitLock(30000);
  try {
    const sh = sheet_();
    if (epoch && String(epoch) !== epoch_()) return JSON.stringify({epoch: epoch_(), last: sh.getLastRow() - 1, stale: true});
    if (rows && rows.length) {
      const acct = whoAmI();
      const vals = rows.map(r => [new Date(), String(r.action || 'label'), String(r.id || ''), String(r.roi || ''),
        String(r.cruise || ''), Number(r.cluster) || '', String(r.group || ''), String(r.group2 || ''),
        String(r.species || ''), String(r.note || ''), !!r.flag, String(r.labeler || ''), String(r.editor || ''),
        String(r.at || ''), acct, !!r.box, conf_(r.conf)]);
      const first = sh.getLastRow() + 1;
      for (const name of TEXT_COLS) sh.getRange(first, HEAD.indexOf(name) + 1, vals.length, 1).setNumberFormat('@');
      sh.getRange(first, 1, vals.length, HEAD.length).setValues(vals);
    }
    return JSON.stringify({epoch: epoch_(), last: sh.getLastRow() - 1});
  } finally {
    lock.releaseLock();
  }
}

/** Label rows after row number `from` (0 = all), oldest first, as JSON text {epoch, last, rows}. */
function getChanges(from) {
  const lock = LockService.getScriptLock();
  lock.waitLock(30000);
  let sh;
  try { sh = sheet_(); } finally { lock.releaseLock(); }  // sheet_() may create the sheet: never twice at once
  const last = sh.getLastRow() - 1;            // data rows (row 1 is the header)
  const start = Math.max(0, Number(from) || 0);
  const rows = [];
  if (last > start) {
    const v = sh.getRange(start + 2, 1, last - start, HEAD.length).getValues();
    for (const r of v) {
      rows.push({action: r[1], id: String(r[2]), roi: String(r[3]), cruise: String(r[4]), cluster: Number(r[5]) || 0,
        group: String(r[6] || ''), group2: String(r[7] || ''), species: String(r[8] || ''), note: String(r[9] || ''),
        flag: r[10] === true, labeler: String(r[11] || ''), editor: String(r[12] || ''), at: atText_(r[13]),
        box: r[15] === true, conf: r[16] === '' || r[16] == null ? 1 : conf_(r[16])});
    }
  }
  return JSON.stringify({epoch: epoch_(), last: Math.max(last, 0), rows: rows});
}

/** Labeler's confidence, 0 to 1 (default 1 = sure). */
function conf_(v) { const x = Number(v); return v === '' || v == null || isNaN(x) ? 1 : Math.max(0, Math.min(1, x)); }

/** labeled_at as the ISO text the page wrote (older rows may have been turned into a Date by Sheets). */
function atText_(v) { return v instanceof Date ? v.toISOString() : String(v || ''); }

/**
 * Start labeling over. Run this from the Apps Script editor (select resetLabels, press Run).
 * The current "labels" sheet is renamed archive_<date> (kept, not deleted), a new empty one is made, and every
 * open labeler page clears its local copy within ~20 seconds.
 */
function resetLabels() {
  const lock = LockService.getScriptLock();
  lock.waitLock(30000);
  try {
    const ss = book_();
    const sh = ss.getSheetByName(SHEET);
    if (sh) archive_(ss, sh);
    PropertiesService.getScriptProperties().setProperty('EPOCH', String(Date.now()));
    sheet_();
    Logger.log('Labels reset. Old labels kept in ' + ss.getUrl());
  } finally {
    lock.releaseLock();
  }
}
