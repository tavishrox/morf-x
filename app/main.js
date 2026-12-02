// MORF-X desktop app: the MORF-X page (web/index.html) in its own window, talking to a Line 6 unit over
// WebUSB. Electron is Chromium, so the page's USB code runs as it does in Chrome; this file only serves the
// page and answers the USB questions a browser would ask the user.
const { app, BrowserWindow, protocol, net, session, shell, nativeTheme } = require('electron');
const path = require('path');
const { pathToFileURL } = require('url');

app.setName('MORF-X');
nativeTheme.themeSource = 'dark';   // a dark title bar to match the app, whatever the Mac's own setting

// The units MORF-X knows (as in podgo-usb.js): POD Go, Helix, HX Effects, HX Stomp, HX Stomp XL.
// Known by product ID: POD Go, Helix, Helix LT, HX Effects, HX Stomp, HX Stomp XL. Others (Helix LT, Helix Rack…) by their
// USB name, as the page does (podgo-usb.js kindByName).
const LINE6 = 0x0e41, PRODUCTS = [0x424b, 0x4248, 0x424a, 0x4245, 0x4246, 0x4253], NAMES = /helix|hx\s*(stomp|effects)|pod\s*go/i;
const isKnown = d => d && d.vendorId === LINE6 && PRODUCTS.includes(d.productId);
const isUnit = d => d && d.vendorId === LINE6 && (PRODUCTS.includes(d.productId) || NAMES.test(d.productName || ''));

// app://morf-x/... serves ./web: a secure origin, so WebUSB, fetch() and IndexedDB work as on the website.
protocol.registerSchemesAsPrivileged([
  { scheme: 'app', privileges: { standard: true, secure: true, supportFetchAPI: true, corsEnabled: true } }
]);
const WEB = path.join(__dirname, 'web');

function createWindow() {
  const win = new BrowserWindow({
    width: 1280, height: 860, minWidth: 900, minHeight: 700, title: 'MORF-X', backgroundColor: '#100e1f',
    icon: path.join(__dirname, 'res', 'MORF-X.png'),
    webPreferences: { contextIsolation: true, sandbox: true, nodeIntegration: false }
  });
  win.on('page-title-updated', e => { e.preventDefault(); win.setTitle('MORF-X'); });
  // The website's nav links to pages the app doesn't carry: hide it. Links leave the app for the browser.
  win.webContents.on('did-finish-load', () => win.webContents.insertCSS('.neon-nav { display: none !important; }'));
  win.webContents.setWindowOpenHandler(({ url }) => { shell.openExternal(url); return { action: 'deny' }; });
  win.webContents.on('will-navigate', (e, url) => {
    if (!url.startsWith('app://morf-x/')) { e.preventDefault(); shell.openExternal(url); }
  });
  win.loadURL('app://morf-x/index.html?app=1');
  if (process.env.MORFX_SELFTEST) require(process.env.MORFX_SELFTEST === '1' ? './selftest' : path.resolve(process.env.MORFX_SELFTEST))(win);
}

// Update check: the newest release on GitHub against this app's version. The app can't replace itself (it isn't
// signed by Apple), so the page shows a banner that opens the download page. Reads only; sends nothing about the user.
const RELEASES = 'https://api.github.com/repos/tavishrox/morf-x/releases/latest';
const DOWNLOAD_PAGE = 'https://tavishrox.github.io/morf-x/#download';
const newer = (a, b) => {          // is version a newer than b? ("0.2.10" > "0.2.9")
  const x = a.split('.').map(Number), y = b.split('.').map(Number);
  for (let i = 0; i < 3; i++) if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) > (y[i] || 0);
  return false;
};
async function updateCheck() {
  const current = app.getVersion(), json = o => new Response(JSON.stringify(o), { headers: { 'content-type': 'application/json' } });
  try {
    const r = await net.fetch(RELEASES, { headers: { accept: 'application/vnd.github+json', 'user-agent': 'MORF-X/' + current } });
    if (!r.ok) throw new Error('GitHub said ' + r.status);
    const rel = await r.json(), latest = String(rel.tag_name || '').replace(/^v/, '');
    return json({ current, latest, newer: !!latest && newer(latest, current), url: DOWNLOAD_PAGE, notes: rel.html_url });
  } catch (e) {
    return json({ current, error: String(e.message || e) });
  }
}

// Every published release (newest first), with the download for this computer, so the user can pick another version
// (go back to an earlier one, or skip ahead). Drafts are left out. Reads only.
const ALL_RELEASES = 'https://api.github.com/repos/tavishrox/morf-x/releases?per_page=50';
const THIS_COMPUTER = { 'darwin-arm64': 'Mac-Apple-Silicon', 'darwin-x64': 'Mac-Intel', 'win32-x64': 'Windows-64-bit',
  'linux-x64': 'Linux-64-bit-Intel-AMD', 'linux-arm64': 'Linux-ARM-64-bit' }[process.platform + '-' + process.arch] || '';
async function releaseList() {
  const current = app.getVersion(), json = o => new Response(JSON.stringify(o), { headers: { 'content-type': 'application/json' } });
  try {
    const r = await net.fetch(ALL_RELEASES, { headers: { accept: 'application/vnd.github+json', 'user-agent': 'MORF-X/' + current } });
    if (!r.ok) throw new Error('GitHub said ' + r.status);
    const list = (await r.json()).filter(x => !x.draft).map(x => {
      const asset = (x.assets || []).find(a => THIS_COMPUTER && a.name.includes(THIS_COMPUTER));
      return { version: String(x.tag_name || '').replace(/^v/, ''), name: x.name || x.tag_name, date: x.published_at,
               prerelease: !!x.prerelease, notes: String(x.body || '').slice(0, 1200), page: x.html_url,
               download: asset ? asset.browser_download_url : null, file: asset ? asset.name : null };
    });
    return json({ current, computer: THIS_COMPUTER, releases: list });
  } catch (e) {
    return json({ current, computer: THIS_COMPUTER, error: String(e.message || e) });
  }
}

app.whenReady().then(() => {
  protocol.handle('app', req => {
    const rel = decodeURIComponent(new URL(req.url).pathname).replace(/^\/+/, '');
    if (rel === '__update') return updateCheck();   // the page asks: is there a newer MORF-X?
    if (rel === '__releases') return releaseList(); // ...and: which versions are there? (Settings > Versions)
    const file = path.normalize(path.join(WEB, rel));
    if (!file.startsWith(WEB)) return new Response('not found', { status: 404 });
    return net.fetch(pathToFileURL(file).toString());
  });

  const ses = session.defaultSession;
  // A browser shows a device chooser here; the app picks the connected Line 6 unit itself.
  ses.on('select-usb-device', (event, details, callback) => {
    event.preventDefault();
    const unit = details.deviceList.find(isKnown) || details.deviceList.find(isUnit);
    callback(unit ? unit.deviceId : '');
  });
  ses.setPermissionCheckHandler((wc, permission) => permission === 'usb' || permission === 'fileSystem');
  ses.setDevicePermissionHandler(details => details.deviceType === 'usb' && isUnit(details.device));

  createWindow();
  app.on('activate', () => { if (BrowserWindow.getAllWindows().length === 0) createWindow(); });
});

app.on('window-all-closed', () => app.quit());
