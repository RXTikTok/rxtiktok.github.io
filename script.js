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

/* ── Changelog ─────────────────────────────────────────────────── */

async function initChangelog() {
    const host = document.getElementById('changelog');
    if (!host) {
        return;
    }

    try {
        const data = await fetch('repo/changelog.json', { cache: 'no-store' }).then((response) => {
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }
            return response.json();
        });

        host.textContent = '';

        data.releases.forEach((release, index) => {
            const details = document.createElement('details');
            details.className = 'changelog-entry';
            details.open = index === 0;

            const summary = document.createElement('summary');
            const version = document.createElement('span');
            version.className = 'change-version';

            const prompt = document.createElement('span');
            prompt.className = 'prompt';
            prompt.textContent = '❯';
            version.append(prompt, document.createTextNode(` v${release.version}`));

            const date = document.createElement('span');
            date.className = 'change-date';
            date.textContent = release.date;

            summary.append(version, date);
            details.append(summary);

            const body = document.createElement('div');
            body.className = 'changelog-body';

            for (const [group, items] of Object.entries(release.groups)) {
                if (!items.length) {
                    continue;
                }

                const groupEl = document.createElement('div');
                groupEl.className = 'change-group';

                const heading = document.createElement('h4');
                heading.textContent = group;
                groupEl.append(heading);

                const list = document.createElement('ul');
                for (const item of items) {
                    const li = document.createElement('li');
                    li.textContent = item;
                    list.append(li);
                }

                groupEl.append(list);
                body.append(groupEl);
            }

            details.append(body);
            host.append(details);
        });
    } catch (error) {
        console.error('Failed to load changelog:', error);
        host.textContent = 'Could not load the changelog.';
    }
}

/* ── Init ──────────────────────────────────────────────────────── */

document.addEventListener('DOMContentLoaded', () => {
    initDownload();
    initChangelog();
});
