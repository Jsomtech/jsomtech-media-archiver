/**
 * JSOMTECH Behance Draft Helper — Content Script (Isolated World)
 *
 * Fetches prepared case study / plates / Retina cover / copy from local http://127.0.0.1:8000
 * via background.js, then delegates file injection to page_hook.js (MAIN world) so React's
 * detached or mounted file inputs receive the files directly!
 * NEVER extracts cookies/passwords and NEVER clicks Behance's final Publish button automatically.
 */

(function initJsomtechCompanion() {
  if (document.getElementById('jsomtech-companion-dock')) return;

  const API_BASE = 'http://127.0.0.1:8000/api/behance';
  const SESSION_PROJECT_KEY = 'jsomtech_active_behance_project_id';

  let projects = [];
  let activePayload = null;
  let uploadMode = 'seamless'; // 'seamless' (1-File Case Study) | 'plates' (Multi-Plate)
  let collapsed = false;
  let reqSeq = 1;
  const pendingResolvers = new Map();

  // --- Listen for MAIN-world bridge responses ---
  window.addEventListener('message', (event) => {
    if (event.source !== window || event.origin !== window.location.origin) return;
    const msg = event.data;
    if (!msg || msg.source !== 'JSOMTECH_MAIN') return;

    if (msg.type === 'INJECT_ARMED') {
      setStatus(msg.message, 'ok');
      return;
    }

    if (msg.type === 'INJECT_COMPLETE' || msg.type === 'SETTINGS_TEXT_COMPLETE') {
      const resolver = pendingResolvers.get(msg.reqId);
      if (resolver) {
        pendingResolvers.delete(msg.reqId);
        resolver(msg);
      } else if (msg.type === 'INJECT_COMPLETE' && msg.ok) {
        setStatus(
          `Uploaded ${msg.count} image(s) into Behance via ${msg.method}! Wait for Behance upload bar to complete, then click "Continue" and press Button 2 here.`,
          'ok'
        );
      }
    }
  });

  function sendToMainBridge(type, payload, timeoutMs = 4500) {
    const reqId = `req_${reqSeq++}_${Date.now()}`;
    return new Promise((resolve) => {
      const timer = setTimeout(() => {
        pendingResolvers.delete(reqId);
        resolve({ timedOut: true, reqId });
      }, timeoutMs);

      pendingResolvers.set(reqId, (res) => {
        clearTimeout(timer);
        resolve(res);
      });

      window.postMessage(
        { source: 'JSOMTECH_EXT', type, reqId, ...payload },
        window.location.origin
      );
    });
  }

  // --- Messaging helpers through MV3 background worker ---

  function bgFetchJson(url, method = 'GET', body = null) {
    return new Promise((resolve, reject) => {
      chrome.runtime.sendMessage(
        { type: 'JSOM_FETCH_JSON', url, method, body },
        (resp) => {
          if (chrome.runtime.lastError) {
            reject(new Error(chrome.runtime.lastError.message));
            return;
          }
          if (!resp || !resp.ok) {
            reject(new Error(resp?.error || 'Local backend request failed.'));
            return;
          }
          resolve(resp.data);
        }
      );
    });
  }

  function bgFetchFilePayload(url, filename) {
    return new Promise((resolve, reject) => {
      chrome.runtime.sendMessage({ type: 'JSOM_FETCH_FILE', url }, (resp) => {
        if (chrome.runtime.lastError) {
          reject(new Error(chrome.runtime.lastError.message));
          return;
        }
        if (!resp || !resp.ok) {
          reject(new Error(resp?.error || 'Image fetch failed.'));
          return;
        }
        resolve({
          filename,
          contentType: resp.contentType || 'image/jpeg',
          base64: resp.base64,
          size: resp.size,
        });
      });
    });
  }

  function parseInitialProjectId() {
    const hashMatch = window.location.hash.match(/jsomtech_project=(\d+)/);
    if (hashMatch) {
      const id = Number(hashMatch[1]);
      sessionStorage.setItem(SESSION_PROJECT_KEY, String(id));
      return id;
    }
    const saved = sessionStorage.getItem(SESSION_PROJECT_KEY);
    return saved ? Number(saved) : null;
  }

  // --- UI Construction ---

  const dock = document.createElement('div');
  dock.id = 'jsomtech-companion-dock';

  const isGalleryPage = window.location.pathname.startsWith('/gallery/');

  dock.innerHTML = `
    <div class="jsom-header">
      <div class="jsom-brand">
        <div class="jsom-logo">J</div>
        <div class="jsom-title-wrap">
          <div class="jsom-title">JSOMTECH ARCHIVE</div>
          <div class="jsom-sub">${isGalleryPage ? 'Published Tracker' : 'Behance Draft Helper v1.2'}</div>
        </div>
      </div>
      <button id="jsom-toggle-btn" class="jsom-icon-btn" type="button">Hide</button>
    </div>
    <div class="jsom-body" id="jsom-body-area">
      <div>
        <span class="jsom-label">Active JSOMTECH Project</span>
        <select id="jsom-project-select" class="jsom-select">
          <option value="">Connecting to localhost:8000...</option>
        </select>
      </div>

      ${
        isGalleryPage
          ? `
        <button id="jsom-save-live-url-btn" class="jsom-primary-btn" type="button">
          Save This Live Behance URL to JSOMTECH
        </button>
      `
          : `
        <div>
          <span class="jsom-label">Upload Style</span>
          <div class="jsom-mode-row">
            <button id="jsom-mode-seamless" class="jsom-mode-btn active" type="button">1-File Case Study</button>
            <button id="jsom-mode-plates" class="jsom-mode-btn" type="button">All 1400px Plates</button>
          </div>
        </div>

        <button id="jsom-fill-canvas-btn" class="jsom-primary-btn" type="button">
          1. Auto-Fill Project Canvas (Images)
        </button>

        <button id="jsom-fill-text-btn" class="jsom-secondary-btn" type="button">
          + Insert Project Text Block on Canvas
        </button>

        <button id="jsom-fill-settings-btn" class="jsom-secondary-btn" type="button">
          2. Auto-Fill Project Info (Title, Desc, Fields, Tags & Cover)
        </button>

        <div>
          <span class="jsom-label">Instant Copy Fallback</span>
          <div class="jsom-copy-grid">
            <button id="jsom-copy-title" class="jsom-mini-btn" type="button">Copy Title</button>
            <button id="jsom-copy-desc" class="jsom-mini-btn" type="button">Copy Desc</button>
            <button id="jsom-copy-tags" class="jsom-mini-btn" type="button">Copy Tags</button>
          </div>
        </div>
      `
      }

      <div id="jsom-status-box" class="jsom-status">
        Loading your prepared JSOMTECH Behance projects...
      </div>

      <div class="jsom-footer-note">
        Never reads cookies/passwords • Never clicks Publish automatically.
      </div>
    </div>
  `;

  document.body.appendChild(dock);

  const toggleBtn = dock.querySelector('#jsom-toggle-btn');
  const selectEl = dock.querySelector('#jsom-project-select');
  const statusBox = dock.querySelector('#jsom-status-box');

  function setStatus(text, kind = '') {
    statusBox.textContent = text;
    statusBox.className = `jsom-status ${kind}`.trim();
  }

  toggleBtn.addEventListener('click', () => {
    collapsed = !collapsed;
    dock.classList.toggle('jsom-collapsed', collapsed);
    toggleBtn.textContent = collapsed ? 'Open' : 'Hide';
  });

  async function loadProjectPayload(projectId) {
    if (!projectId) return;
    sessionStorage.setItem(SESSION_PROJECT_KEY, String(projectId));
    setStatus('Loading project assets & copy from JSOMTECH Archive...');
    try {
      activePayload = await bgFetchJson(`${API_BASE}/projects/${projectId}/companion-payload`);
      setStatus(
        `Ready: "${activePayload.title}" (1-File Seamless Case Study + ${activePayload.plates.length} plates + Retina Cover).`,
        'ok'
      );
    } catch (err) {
      setStatus(err.message, 'err');
    }
  }

  selectEl.addEventListener('change', () => {
    if (selectEl.value) loadProjectPayload(Number(selectEl.value));
  });

  if (!isGalleryPage) {
    const btnSeamless = dock.querySelector('#jsom-mode-seamless');
    const btnPlates = dock.querySelector('#jsom-mode-plates');
    const btnFillCanvas = dock.querySelector('#jsom-fill-canvas-btn');
    const btnFillText = dock.querySelector('#jsom-fill-text-btn');
    const btnFillSettings = dock.querySelector('#jsom-fill-settings-btn');

    btnSeamless.addEventListener('click', () => {
      uploadMode = 'seamless';
      btnSeamless.classList.add('active');
      btnPlates.classList.remove('active');
    });

    btnPlates.addEventListener('click', () => {
      uploadMode = 'plates';
      btnPlates.classList.add('active');
      btnSeamless.classList.remove('active');
    });

    btnFillCanvas.addEventListener('click', async () => {
      if (!activePayload) {
        setStatus('Select a JSOMTECH project first.', 'err');
        return;
      }
      btnFillCanvas.disabled = true;
      try {
        const filesToSend = [];
        if (uploadMode === 'seamless') {
          setStatus('Fetching 1-File Seamless Case Study from local archive...');
          filesToSend.push(
            await bgFetchFilePayload(
              activePayload.case_study.url,
              activePayload.case_study.filename
            )
          );
        } else {
          setStatus(`Fetching ${activePayload.plates.length} showcase plates...`);
          for (const pl of activePayload.plates) {
            filesToSend.push(await bgFetchFilePayload(pl.url, pl.filename));
          }
        }

        setStatus('Injecting into Behance React editor...');
        const res = await sendToMainBridge('INJECT_FILES', {
          targetKind: 'image',
          files: filesToSend,
        });

        if (res && res.ok) {
          setStatus(
            `Uploaded ${res.count} image(s) into Behance (${res.method})! Wait for Behance upload bar to complete, then click "Continue" and press Button 2 here.`,
            'ok'
          );
        } else if (res && res.timedOut) {
          setStatus(
            'Armed! Now click Behance\'s blue "Image" circle directly — JSOMTECH will inject your Case Study automatically without opening Windows File Explorer!',
            'ok'
          );
        } else {
          setStatus(res?.error || 'Could not inject image automatically.', 'err');
        }
      } catch (err) {
        setStatus(`Upload error: ${err.message}`, 'err');
      } finally {
        btnFillCanvas.disabled = false;
      }
    });

    btnFillText.addEventListener('click', async () => {
      if (!activePayload) {
        setStatus('Select a JSOMTECH project first.', 'err');
        return;
      }
      btnFillText.disabled = true;
      try {
        setStatus('Inserting formatted project title & description block onto Behance canvas...');
        const res = await sendToMainBridge('INSERT_CANVAS_TEXT', {
          title: activePayload.title,
          description: activePayload.description,
        });
        if (res?.filled?.length) {
          setStatus('Inserted Project Title & Description text block on Behance canvas!', 'ok');
        } else {
          await navigator.clipboard.writeText(`${activePayload.title}\n\n${activePayload.description}`).catch(() => {});
          setStatus('Click "Text" in Behance and press Ctrl+V (full text copied to clipboard!).', 'ok');
        }
      } finally {
        btnFillText.disabled = false;
      }
    });

    btnFillSettings.addEventListener('click', async () => {
      if (!activePayload) {
        setStatus('Select a JSOMTECH project first.', 'err');
        return;
      }
      btnFillSettings.disabled = true;
      try {
        setStatus('Auto-filling Project Title, Description, Creative Fields, Tags & Retina Cover...');
        const textRes = await sendToMainBridge(
          'FILL_PROJECT_INFORMATION',
          {
            title: activePayload.title,
            description: activePayload.description,
            tags: activePayload.tags,
            creative_fields: activePayload.creative_fields,
          },
          8000
        );
        const filled = Array.isArray(textRes?.filled) ? [...textRes.filled] : [];

        const coverFile = await bgFetchFilePayload(
          activePayload.cover.url,
          activePayload.cover.filename
        );
        const covRes = await sendToMainBridge('INJECT_FILES', {
          targetKind: 'cover',
          files: [coverFile],
        });
        if (covRes && covRes.ok) {
          filled.push('Retina Cover');
        }

        if (filled.length > 0) {
          setStatus(
            `Auto-filled Project Information: ${filled.join(', ')}! Review all fields & preview, then click Publish manually.`,
            'ok'
          );
        } else {
          await navigator.clipboard.writeText(activePayload.title).catch(() => {});
          setStatus(
            'Click "Continue" / "Settings" in Behance first so Project Information is open, then click Button 2 again! (Title copied to clipboard.)',
            'err'
          );
        }
      } catch (err) {
        setStatus(`Settings error: ${err.message}`, 'err');
      } finally {
        btnFillSettings.disabled = false;
      }
    });

    const wireCopy = (selector, getter, label) => {
      dock.querySelector(selector).addEventListener('click', async () => {
        if (!activePayload) return;
        await navigator.clipboard.writeText(getter());
        setStatus(`Copied ${label} to clipboard.`, 'ok');
      });
    };
    wireCopy('#jsom-copy-title', () => activePayload.title, 'Project Title');
    wireCopy('#jsom-copy-desc', () => activePayload.description, 'Project Description');
    wireCopy('#jsom-copy-tags', () => activePayload.tags.join(', '), 'Behance Tags');
  } else {
    const saveLiveBtn = dock.querySelector('#jsom-save-live-url-btn');
    saveLiveBtn.addEventListener('click', async () => {
      const pid = Number(selectEl.value);
      if (!pid) {
        setStatus('Select the matching JSOMTECH project first.', 'err');
        return;
      }
      saveLiveBtn.disabled = true;
      try {
        await bgFetchJson(`${API_BASE}/projects/${pid}/status`, 'POST', {
          target_status: 'published',
          explicit_approval: true,
          behance_project_url: window.location.href.split('#')[0],
        });
        setStatus(
          `Saved live Behance URL (${window.location.href.split('#')[0]}) to JSOMTECH MEDIA ARCHIVE!`,
          'ok'
        );
      } catch (err) {
        setStatus(`Could not save URL: ${err.message}`, 'err');
      } finally {
        saveLiveBtn.disabled = false;
      }
    });
  }

  async function bootstrap() {
    try {
      projects = await bgFetchJson(`${API_BASE}/projects`);
      if (!Array.isArray(projects) || projects.length === 0) {
        selectEl.innerHTML = '<option value="">No Behance projects found</option>';
        setStatus('Create a Behance project in http://127.0.0.1:5175 first.', 'err');
        return;
      }

      selectEl.innerHTML = projects
        .map((p) => `<option value="${p.id}">[${p.project_uid}] ${p.title}</option>`)
        .join('');

      const preferredId = parseInitialProjectId();
      const chosen =
        (preferredId && projects.find((p) => p.id === preferredId)) || projects[0];
      selectEl.value = String(chosen.id);
      await loadProjectPayload(chosen.id);
    } catch (err) {
      selectEl.innerHTML = '<option value="">Backend offline</option>';
      setStatus(err.message, 'err');
    }
  }

  bootstrap();
})();
