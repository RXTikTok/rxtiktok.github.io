const RAW_SOURCE_URL = 'https://raw.githubusercontent.com/RXTikTok/rxtiktok.github.io/refs/heads/main/source.json';
const REPO_URL = 'https://rxtiktok.github.io/repo/';

let appData = null;

/* ── Clipboard ─────────────────────────────────────────────────── */

function copyWithFeedback(url, btnId, labelId) {
    const btn = document.getElementById(btnId);
    const label = document.getElementById(labelId);
    if (!btn || !label) {
        return;
    }

    const originalText = label.textContent;
    navigator.clipboard.writeText(url).then(() => {
        label.textContent = '✓ copied';
        btn.classList.add('is-copied');

        setTimeout(() => {
            label.textContent = originalText;
            btn.classList.remove('is-copied');
        }, 2000);
    }).catch(() => {
        alert('Failed to copy. Please copy manually: ' + url);
    });
}

function copySourceUrl() {
    copyWithFeedback(RAW_SOURCE_URL, 'sourceCopyBtn', 'sourceCopyText');
}

function copyRepoUrl() {
    copyWithFeedback(REPO_URL, 'repoCopyBtn', 'repoCopyText');
}

/* ── Download ──────────────────────────────────────────────────── */

async function initDownload() {
    const textEl = document.getElementById('downloadText');
    if (!textEl) {
        return;
    }

    try {
        const response = await fetch('source.json', { cache: 'no-store' });
        const data = await response.json();
        appData = data.apps[0];

        const sizeInMB = Math.round(appData.size / (1024 * 1024));
        textEl.textContent = `Download ${appData.name} v${appData.version}`;
        document.getElementById('downloadSize').textContent = `${sizeInMB} MB`;
    } catch (error) {
        console.error('Failed to load app data:', error);
        textEl.textContent = 'Download RXTikTok';
    }
}

function downloadIPA() {
    if (!appData) {
        alert('App data not loaded yet. Please try again.');
        return;
    }

    const link = document.createElement('a');
    link.href = appData.downloadURL;
    link.download = `${appData.name}-v${appData.version}.ipa`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);

    const btn = document.getElementById('downloadBtn');
    const textEl = document.getElementById('downloadText');
    if (!btn || !textEl) {
        return;
    }

    const originalText = textEl.textContent;
    textEl.textContent = 'Download started…';
    btn.classList.add('is-downloading');

    setTimeout(() => {
        textEl.textContent = originalText;
        btn.classList.remove('is-downloading');
    }, 3000);
}

/* ── APT packages ──────────────────────────────────────────────── */

function parsePackages(text) {
    return text.trim().split(/\n\s*\n/).map((block) => {
        const fields = {};
        let lastKey = null;

        for (const line of block.split('\n')) {
            if (/^[ \t]/.test(line)) {
                if (lastKey) {
                    fields[lastKey] += '\n' + line.trim();
                }
                continue;
            }

            const colon = line.indexOf(':');
            if (colon === -1) {
                continue;
            }

            lastKey = line.slice(0, colon).trim();
            fields[lastKey] = line.slice(colon + 1).trim();
        }

        return fields;
    }).filter((fields) => fields.Package);
}

function archLabel(arch) {
    const labels = {
        'iphoneos-arm': 'rootful',
        'iphoneos-arm64': 'rootless',
        'iphoneos-arm64e': 'roothide',
    };
    return labels[arch] || arch;
}

async function initPackages() {
    const list = document.getElementById('packageList');
    if (!list) {
        return;
    }

    try {
        const text = await fetch('repo/Packages', { cache: 'no-store' }).then((response) => {
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }
            return response.text();
        });

        const groups = new Map();
        for (const fields of parsePackages(text)) {
            const key = `${fields.Package}@${fields.Version}`;
            let group = groups.get(key);

            if (!group) {
                group = {
                    package: fields.Package,
                    name: fields.Name || fields.Package,
                    version: fields.Version,
                    archs: new Set(),
                };
                groups.set(key, group);
            }

            if (fields.Architecture) {
                group.archs.add(fields.Architecture);
            }
        }

        list.textContent = '';

        if (groups.size === 0) {
            list.textContent = 'No packages published yet.';
            return;
        }

        const rows = [...groups.values()].sort((a, b) => a.package.localeCompare(b.package));

        for (const group of rows) {
            const row = document.createElement('div');
            row.className = 'package-row';

            const info = document.createElement('div');
            const name = document.createElement('div');
            name.className = 'package-name';
            name.textContent = group.name;
            const id = document.createElement('div');
            id.className = 'package-id';
            id.textContent = group.package;
            info.append(name, id);

            const tags = document.createElement('div');
            tags.className = 'package-tags';

            const version = document.createElement('span');
            version.className = 'tag';
            version.textContent = `v${group.version}`;
            tags.append(version);

            for (const arch of [...group.archs].sort()) {
                const tag = document.createElement('span');
                tag.className = 'tag';
                tag.textContent = archLabel(arch);
                tags.append(tag);
            }

            row.append(info, tags);
            list.append(row);
        }
    } catch (error) {
        console.error('Failed to load packages:', error);
        list.textContent = 'Could not load the package list.';
    }
}

/* ── Init ──────────────────────────────────────────────────────── */

document.addEventListener('DOMContentLoaded', () => {
    initDownload();
    initPackages();
});
