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

/* ── Init ──────────────────────────────────────────────────────── */

document.addEventListener('DOMContentLoaded', () => {
    initDownload();
});
