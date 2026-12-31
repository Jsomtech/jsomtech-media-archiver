/**
 * JSOMTECH Behance Draft Helper v1.2 — MAIN-world File & Project Information Bridge
 *
 * Runs strictly on behance.net/portfolio/editor & /gallery.
 * Dormant until the user explicitly clicks a button in the JSOMTECH dock.
 * - Injects prepared 1-File Seamless Case Study / 1400px plates / Retina cover into Behance's React inputs
 * - Auto-fills Project Information (Title, Description, Creative Fields, Tags, Cover)
 * - NEVER reads cookies/passwords and NEVER clicks Behance's final Publish button automatically.
 */

(function initJsomtechMainBridge() {
  if (window.__jsomtechMainBridgeLoaded) return;
  window.__jsomtechMainBridgeLoaded = true;

  const nativeInputClick = HTMLInputElement.prototype.click;
  const nativeShowOpenFilePicker = window.showOpenFilePicker
    ? window.showOpenFilePicker.bind(window)
    : null;

  let armedFiles = null;
  let armedUntil = 0;
  let armedReqId = null;

  function disarm() {
    armedFiles = null;
    armedUntil = 0;
    armedReqId = null;
  }

  function isArmed() {
    if (!armedFiles || Date.now() > armedUntil) {
      disarm();
      return false;
    }
    return true;
  }

  function postBack(type, payload) {
    window.postMessage({ source: 'JSOMTECH_MAIN', type, ...payload }, window.location.origin);
  }

  function sleep(ms) {
    return new Promise((r) => setTimeout(r, ms));
  }

  function base64ToFile(item) {
    const bin = atob(item.base64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    const blob = new Blob([bytes], { type: item.contentType || 'image/jpeg' });
    return new File([blob], item.filename || 'poster.jpg', {
      type: item.contentType || 'image/jpeg',
      lastModified: Date.now(),
    });
  }

  function queryAllDeep(selector, root = document) {
    const results = [];
    const visit = (node) => {
      if (!node || !node.querySelectorAll) return;
      try {
        results.push(...node.querySelectorAll(selector));
      } catch {
        // ignore
      }
      const all = node.querySelectorAll('*');
      for (const el of all) {
        if (el.shadowRoot) visit(el.shadowRoot);
      }
    };
    visit(root);
    return results;
  }

  function isVisible(el) {
    if (!el || (el.closest && el.closest('#jsomtech-companion-dock'))) return false;
    const rect = el.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0 && getComputedStyle(el).visibility !== 'hidden';
  }

  function assignFilesToInput(inputEl, files) {
    const dt = new DataTransfer();
    const list = inputEl.multiple ? files : files.slice(0, 1);
    for (const f of list) dt.items.add(f);

    const filesSetter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'files')?.set;
    if (filesSetter) {
      filesSetter.call(inputEl, dt.files);
    } else {
      inputEl.files = dt.files;
    }

    inputEl.dispatchEvent(new Event('input', { bubbles: true, composed: true }));
    inputEl.dispatchEvent(new Event('change', { bubbles: true, composed: true }));

    const reactPropsKey = Object.keys(inputEl).find((k) => k.startsWith('__reactProps$'));
    if (reactPropsKey && typeof inputEl[reactPropsKey]?.onChange === 'function') {
      try {
        inputEl[reactPropsKey].onChange({
          target: inputEl,
          currentTarget: inputEl,
          nativeEvent: new Event('change'),
          preventDefault() {},
          stopPropagation() {},
        });
      } catch {
        // native event already fired
      }
    }
  }

  // Hook 1: Intercept HTMLInputElement.prototype.click ONLY while armed by user click
  HTMLInputElement.prototype.click = function jsomtechPatchedClick() {
    if (this && this.type === 'file' && isArmed()) {
      const files = armedFiles;
      const reqId = armedReqId;
      disarm();
      assignFilesToInput(this, files);
      postBack('INJECT_COMPLETE', {
        reqId,
        ok: true,
        method: 'intercepted_input_click',
        count: files.length,
      });
      return;
    }
    return nativeInputClick.apply(this, arguments);
  };

  // Hook 2: Intercept showOpenFilePicker ONLY while armed
  if (nativeShowOpenFilePicker) {
    window.showOpenFilePicker = async function jsomtechPatchedPicker(options) {
      if (isArmed()) {
        const files = armedFiles;
        const reqId = armedReqId;
        disarm();
        const handles = files.map((file) => ({
          kind: 'file',
          name: file.name,
          async getFile() {
            return file;
          },
          async queryPermission() {
            return 'granted';
          },
          async requestPermission() {
            return 'granted';
          },
        }));
        postBack('INJECT_COMPLETE', {
          reqId,
          ok: true,
          method: 'intercepted_file_picker_api',
          count: files.length,
        });
        return handles;
      }
      return nativeShowOpenFilePicker(options);
    };
  }

  function findBehanceImageTrigger(targetKind) {
    const allEls = queryAllDeep('button, a, label, [role="button"], li, div');
    if (targetKind === 'cover') {
      return allEls.find((el) => {
        if (!isVisible(el)) return false;
        const txt = (el.textContent || '').replace(/\s+/g, ' ').trim().toLowerCase();
        const aria = (el.getAttribute('aria-label') || '').toLowerCase();
        return (
          txt === 'edit cover image' ||
          txt === 'upload cover image' ||
          txt === 'upload image' ||
          txt === 'replace cover' ||
          txt === 'add cover image' ||
          aria.includes('cover image')
        );
      });
    }

    const exactMatch = allEls.find((el) => {
      if (!isVisible(el)) return false;
      const txt = (el.textContent || '').replace(/\s+/g, ' ').trim().toLowerCase();
      return txt === 'image';
    });
    if (exactMatch) {
      return (
        exactMatch.closest('button, label, a, [role="button"], li') ||
        exactMatch.parentElement ||
        exactMatch
      );
    }

    return allEls.find((el) => {
      if (!isVisible(el)) return false;
      const aria = (el.getAttribute('aria-label') || '').toLowerCase();
      return aria === 'image' || aria.includes('add image') || aria.includes('upload image');
    });
  }

  function findMountedImageFileInputs(preferDialog) {
    const dialogRoot = preferDialog
      ? queryAllDeep('[role="dialog"], .rf-modal, [class*="Modal" i], [class*="Dialog" i], [class*="Settings" i]').find(
          (el) => isVisible(el)
        ) || document
      : document;
    const inputs = queryAllDeep('input[type="file"]', dialogRoot).filter(
      (el) => !el.closest('#jsomtech-companion-dock')
    );
    return inputs.filter((el) => {
      const accept = (el.getAttribute('accept') || '').toLowerCase();
      return (
        !accept ||
        accept.includes('image') ||
        accept.includes('jpg') ||
        accept.includes('jpeg') ||
        accept.includes('png')
      );
    });
  }

  function setNativeValue(inputEl, rawVal) {
    let val = String(rawVal || '');
    const maxLen = Number(inputEl.getAttribute('maxlength') || inputEl.maxLength || 0);
    if (maxLen > 0 && val.length > maxLen) {
      // Trim cleanly at word boundary to respect Behance character limits
      const sliced = val.slice(0, maxLen);
      const lastSpace = sliced.lastIndexOf(' ');
      val = lastSpace > maxLen * 0.6 ? sliced.slice(0, lastSpace) : sliced;
    }

    const proto =
      inputEl.tagName === 'TEXTAREA'
        ? window.HTMLTextAreaElement.prototype
        : window.HTMLInputElement.prototype;
    const setter = Object.getOwnPropertyDescriptor(proto, 'value')?.set;
    if (setter) setter.call(inputEl, val);
    else inputEl.value = val;

    inputEl.dispatchEvent(new Event('input', { bubbles: true, composed: true }));
    inputEl.dispatchEvent(new Event('change', { bubbles: true, composed: true }));

    const reactPropsKey = Object.keys(inputEl).find((k) => k.startsWith('__reactProps$'));
    if (reactPropsKey && typeof inputEl[reactPropsKey]?.onChange === 'function') {
      try {
        inputEl[reactPropsKey].onChange({
          target: inputEl,
          currentTarget: inputEl,
          nativeEvent: new Event('input'),
        });
      } catch {
        // ignore
      }
    }
  }

  function getFieldContextText(el) {
    const parts = [
      el.name || '',
      el.id || '',
      el.placeholder || '',
      el.getAttribute('aria-label') || '',
    ];

    if (el.id) {
      const explicitLabel = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
      if (explicitLabel) parts.push(explicitLabel.textContent || '');
    }

    const ariaLabelledBy = el.getAttribute('aria-labelledby');
    if (ariaLabelledBy) {
      for (const lid of ariaLabelledBy.split(/\s+/)) {
        const lEl = document.getElementById(lid);
        if (lEl) parts.push(lEl.textContent || '');
      }
    }

    // Check closest wrapper's <label>, heading, or legend
    const container = el.closest('label, fieldset, [class*="Field" i], [class*="FormGroup" i], [class*="Input" i], [class*="Section" i], div');
    if (container) {
      const lbl = container.querySelector('label, legend, h2, h3, h4, [class*="Label" i]');
      if (lbl && lbl !== el) parts.push(lbl.textContent || '');
      if (container.parentElement) {
        const prev = container.parentElement.querySelector('label, h3, h4, [class*="Label" i]');
        if (prev && prev !== el) parts.push(prev.textContent || '');
      }
    }

    return parts.join(' ').replace(/\s+/g, ' ').trim().toLowerCase();
  }

  function pressEnter(el) {
    for (const evtType of ['keydown', 'keypress', 'keyup']) {
      el.dispatchEvent(
        new KeyboardEvent(evtType, {
          key: 'Enter',
          code: 'Enter',
          keyCode: 13,
          which: 13,
          bubbles: true,
          cancelable: true,
          composed: true,
        })
      );
    }
  }

  async function selectCreativeFields(fields) {
    if (!Array.isArray(fields) || fields.length === 0) return 0;
    const targets = fields.slice(0, 3);
    let selectedCount = 0;

    // Case A: Direct visible checkboxes or clickable field pills
    const allLabelsOrBtns = queryAllDeep('label, button, [role="option"], [role="checkbox"], li').filter(isVisible);
    for (const fieldName of targets) {
      const lower = fieldName.toLowerCase();
      const direct = allLabelsOrBtns.find(
        (el) => (el.textContent || '').replace(/\s+/g, ' ').trim().toLowerCase() === lower
      );
      if (direct) {
        const cb = direct.querySelector('input[type="checkbox"]');
        if (cb && !cb.checked) {
          cb.click();
          selectedCount++;
        } else if (!cb && direct.getAttribute('aria-selected') !== 'true') {
          direct.click();
          selectedCount++;
        }
      }
    }
    if (selectedCount > 0) return selectedCount;

    // Case B: Behance searchable combobox / input ("How would you categorize this project?" / "Creative Fields")
    const inputs = queryAllDeep('input[type="text"], input[type="search"], input:not([type])').filter(isVisible);
    const fieldInput = inputs.find((el) => {
      const ctx = getFieldContextText(el);
      return (
        ctx.includes('categorize') ||
        ctx.includes('creative field') ||
        ctx.includes('select up to 3') ||
        ctx.includes('project field')
      );
    });

    if (fieldInput) {
      for (const fieldName of targets) {
        fieldInput.focus();
        fieldInput.click();
        setNativeValue(fieldInput, fieldName);
        await sleep(260);

        const options = queryAllDeep('[role="option"], [class*="Option" i], [class*="MenuItem" i], [class*="Suggestion" i], li').filter(isVisible);
        const match =
          options.find(
            (o) => (o.textContent || '').replace(/\s+/g, ' ').trim().toLowerCase() === fieldName.toLowerCase()
          ) ||
          options.find((o) =>
            (o.textContent || '').replace(/\s+/g, ' ').trim().toLowerCase().includes(fieldName.toLowerCase())
          );

        if (match) {
          match.click();
          selectedCount++;
          await sleep(160);
        } else {
          pressEnter(fieldInput);
          await sleep(120);
        }
      }
    }

    return selectedCount;
  }

  window.addEventListener('message', async (event) => {
    if (event.source !== window || event.origin !== window.location.origin) return;
    const msg = event.data;
    if (!msg || msg.source !== 'JSOMTECH_EXT') return;

    if (msg.type === 'INJECT_FILES') {
      const reqId = msg.reqId;
      const targetKind = msg.targetKind || 'image';
      const files = (msg.files || []).map(base64ToFile);

      if (files.length === 0) {
        postBack('INJECT_COMPLETE', { reqId, ok: false, error: 'No files provided.' });
        return;
      }

      const mounted = findMountedImageFileInputs(targetKind === 'cover');
      if (mounted.length > 0) {
        const chosen = targetKind === 'cover' ? mounted[mounted.length - 1] : mounted[0];
        assignFilesToInput(chosen, files);
        postBack('INJECT_COMPLETE', {
          reqId,
          ok: true,
          method: 'mounted_file_input',
          count: files.length,
        });
        return;
      }

      armedFiles = files;
      armedUntil = Date.now() + 12000;
      armedReqId = reqId;

      const trigger = findBehanceImageTrigger(targetKind);
      if (trigger) {
        trigger.click();
        for (let i = 0; i < 12; i++) {
          await sleep(120);
          if (!isArmed()) return;
          const newlyMounted = findMountedImageFileInputs(targetKind === 'cover');
          if (newlyMounted.length > 0) {
            const f = armedFiles;
            disarm();
            assignFilesToInput(newlyMounted[newlyMounted.length - 1], f);
            postBack('INJECT_COMPLETE', {
              reqId,
              ok: true,
              method: 'newly_mounted_file_input',
              count: f.length,
            });
            return;
          }
        }
      }

      if (isArmed()) {
        postBack('INJECT_ARMED', {
          reqId,
          message:
            targetKind === 'cover'
              ? 'Ready! Click Behance\'s Cover Upload area now (within 10s) — JSOMTECH will inject your Retina cover automatically.'
              : 'Ready! Click Behance\'s blue "Image" circle now (within 10s) — JSOMTECH will inject your Case Study automatically!',
        });
      }
    }

    if (msg.type === 'FILL_PROJECT_INFORMATION') {
      const reqId = msg.reqId;
      const filled = [];
      const allInputs = queryAllDeep(
        'input[type="text"], input[type="search"], input:not([type]), textarea, [contenteditable="true"]'
      ).filter(isVisible);

      // 1. Project Title
      const titleInput = allInputs.find((el) => {
        if (el.tagName === 'TEXTAREA' || el.isContentEditable) return false;
        const ctx = getFieldContextText(el);
        return (
          ctx.includes('project title') ||
          ctx.includes('give your project a title') ||
          (ctx.includes('title') && !ctx.includes('subtitle'))
        );
      });
      if (titleInput && msg.title) {
        titleInput.focus();
        setNativeValue(titleInput, msg.title);
        titleInput.dispatchEvent(new Event('blur', { bubbles: true }));
        filled.push('Project Title');
      }

      // 2. Project Description (textarea or contenteditable inside Settings / Project Information)
      const descInput = allInputs.find((el) => {
        const ctx = getFieldContextText(el);
        return (
          el.tagName === 'TEXTAREA' ||
          ctx.includes('project description') ||
          ctx.includes('describe your project') ||
          ctx.includes('description')
        );
      });
      if (descInput && msg.description) {
        descInput.focus();
        if (descInput.isContentEditable) {
          descInput.textContent = msg.description;
          descInput.dispatchEvent(new Event('input', { bubbles: true, composed: true }));
        } else {
          setNativeValue(descInput, msg.description);
        }
        filled.push('Description');
      }

      // 3. Project Tags (up to 10 tags)
      const tagInput = allInputs.find((el) => {
        if (el === titleInput || el === descInput || el.tagName === 'TEXTAREA') return false;
        const ctx = getFieldContextText(el);
        return ctx.includes('project tag') || ctx.includes('add tag') || ctx.includes('keyword') || ctx.includes('tag');
      });
      if (tagInput && Array.isArray(msg.tags) && msg.tags.length > 0) {
        tagInput.focus();
        tagInput.click();
        let added = 0;
        for (const tag of msg.tags.slice(0, 10)) {
          setNativeValue(tagInput, tag);
          await sleep(60);
          pressEnter(tagInput);
          await sleep(90);
          added++;
        }
        filled.push(`${added} Tags`);
      }

      // 4. Creative Fields ("How would you categorize this project?" — up to 3)
      if (Array.isArray(msg.creative_fields) && msg.creative_fields.length > 0) {
        const cfCount = await selectCreativeFields(msg.creative_fields);
        if (cfCount > 0) {
          filled.push(`${cfCount} Creative Field(s)`);
        }
      }

      postBack('SETTINGS_TEXT_COMPLETE', { reqId, filled });
    }

    if (msg.type === 'INSERT_CANVAS_TEXT') {
      const reqId = msg.reqId;
      // Optional: click Behance's "Text" button and fill the rich-text editor block on the canvas
      const textTriggers = queryAllDeep('button, a, div[role="button"], li').filter(isVisible);
      const textBtn = textTriggers.find((el) => {
        const txt = (el.textContent || '').replace(/\s+/g, ' ').trim().toLowerCase();
        return txt === 'text';
      });
      if (textBtn) {
        (textBtn.closest('button, a, [role="button"], li') || textBtn).click();
        await sleep(450);
      }

      const editors = queryAllDeep('[contenteditable="true"], textarea').filter(isVisible);
      if (editors.length > 0 && msg.description) {
        const target = editors[editors.length - 1];
        target.focus();
        if (target.isContentEditable) {
          document.execCommand('insertText', false, `${msg.title}\n\n${msg.description}`);
          if (!target.textContent || target.textContent.trim().length < 10) {
            target.innerText = `${msg.title}\n\n${msg.description}`;
            target.dispatchEvent(new Event('input', { bubbles: true, composed: true }));
          }
        } else {
          setNativeValue(target, `${msg.title}\n\n${msg.description}`);
        }
        postBack('SETTINGS_TEXT_COMPLETE', { reqId, filled: ['Canvas Text Block'] });
      } else {
        postBack('SETTINGS_TEXT_COMPLETE', { reqId, filled: [] });
      }
    }
  });
})();
