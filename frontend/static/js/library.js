document.addEventListener('DOMContentLoaded', () => {
    // 0. Paper Light / Charcoal Dark Mode Toggle
    const applyThemeUI = (theme) => {
        const icon = document.getElementById('themeIcon');
        const label = document.getElementById('themeLabel');
        const mobileBtn = document.getElementById('mobileThemeToggle');
        const isDark = theme === 'dark';
        if (icon) icon.className = isDark ? 'bi bi-sun' : 'bi bi-moon-stars';
        if (label) label.textContent = isDark ? 'Paper Mode' : 'Dark Mode';
        if (mobileBtn) mobileBtn.innerHTML = isDark ? '<i class="bi bi-sun"></i>' : '<i class="bi bi-moon-stars"></i>';
    };
    const currentTheme = document.documentElement.getAttribute('data-theme') || 'light';
    applyThemeUI(currentTheme);
    ['themeToggle', 'mobileThemeToggle'].forEach((id) => {
        const btn = document.getElementById(id);
        if (btn) {
            btn.addEventListener('click', () => {
                const next = (document.documentElement.getAttribute('data-theme') || 'light') === 'dark' ? 'light' : 'dark';
                document.documentElement.setAttribute('data-theme', next);
                try { localStorage.setItem('papr-theme', next); } catch {}
                applyThemeUI(next);
            });
        }
    });

    // 0b. Lightweight Anime.js entrance animations (when loaded)
    if (window.anime && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
        const cards = document.querySelectorAll('.dl-book-card, .dl-stat-card, .papr-quote-card');
        if (cards.length > 0) {
            window.anime({
                targets: cards,
                opacity: [0, 1],
                translateY: [14, 0],
                duration: 420,
                delay: window.anime.stagger(35, { start: 40 }),
                easing: 'easeOutCubic',
            });
        }
        const hero = document.querySelector('.dl-hero');
        if (hero) {
            window.anime({
                targets: hero,
                opacity: [0.2, 1],
                translateY: [10, 0],
                duration: 500,
                easing: 'easeOutQuad',
            });
        }
    }

    // 1. Auto-dismiss non-error alerts smoothly
    document.querySelectorAll('.alert.alert-success, .alert.alert-info').forEach((alertEl) => {
        setTimeout(() => {
            if (window.bootstrap && window.bootstrap.Alert) {
                window.bootstrap.Alert.getOrCreateInstance(alertEl).close();
            }
        }, 5000);
    });

    // 2. Collapsible desktop sidebar persisted in localStorage
    const shell = document.getElementById('paprShell');
    const toggleBtn = document.getElementById('sidebarToggle');
    if (shell && toggleBtn) {
        if (localStorage.getItem('papr_sidebar_collapsed') === '1') {
            shell.classList.add('dl-sidebar-collapsed');
        }
        toggleBtn.addEventListener('click', () => {
            shell.classList.toggle('dl-sidebar-collapsed');
            localStorage.setItem(
                'papr_sidebar_collapsed',
                shell.classList.contains('dl-sidebar-collapsed') ? '1' : '0'
            );
        });
    }

    // 3. Confirmation prompt for destructive actions
    document.querySelectorAll('form[data-confirm]').forEach((form) => {
        form.addEventListener('submit', (e) => {
            const msg = form.getAttribute('data-confirm') || 'Are you sure you want to continue?';
            if (!window.confirm(msg)) {
                e.preventDefault();
            }
        });
    });

    // 4. Search Autocomplete + Recent Searches (localStorage)
    document.querySelectorAll('input[data-autocomplete-url]').forEach((input) => {
        const url = input.getAttribute('data-autocomplete-url');
        const wrap = input.closest('.dl-autocomplete-wrap');
        if (!wrap) return;
        const menu = wrap.querySelector('.dl-autocomplete-menu');
        if (!menu) return;

        let debounceTimer = null;

        const saveRecentSearch = (term) => {
            const cleaned = term.trim();
            if (!cleaned) return;
            let recent = [];
            try {
                recent = JSON.parse(localStorage.getItem('papr_recent_searches') || '[]');
            } catch {
                recent = [];
            }
            recent = [cleaned, ...recent.filter((x) => x.toLowerCase() !== cleaned.toLowerCase())].slice(0, 5);
            localStorage.setItem('papr_recent_searches', JSON.stringify(recent));
        };

        const form = input.closest('form');
        if (form) {
            form.addEventListener('submit', () => saveRecentSearch(input.value));
        }

        const renderRecent = () => {
            let recent = [];
            try {
                recent = JSON.parse(localStorage.getItem('papr_recent_searches') || '[]');
            } catch {
                recent = [];
            }
            if (!recent.length) {
                menu.style.display = 'none';
                return;
            }
            menu.innerHTML = `<div class="px-3 py-1 small fw-semibold text-muted border-bottom" style="border-color: var(--dl-border) !important;">Recent searches</div>` +
                recent.map((q) => `
                    <a href="/books/?q=${encodeURIComponent(q)}" class="dl-autocomplete-item">
                        <span><i class="bi bi-clock-history me-2 text-muted"></i>${q.replace(/</g, '&lt;')}</span>
                    </a>
                `).join('');
            menu.style.display = 'block';
        };

        input.addEventListener('focus', () => {
            if (!input.value.trim()) renderRecent();
        });

        input.addEventListener('input', () => {
            const q = input.value.trim();
            clearTimeout(debounceTimer);
            if (!q) {
                renderRecent();
                return;
            }
            if (q.length < 2) {
                menu.style.display = 'none';
                return;
            }
            menu.innerHTML = `<div class="p-3"><div class="dl-skeleton mb-2" style="height:14px;width:70%;"></div><div class="dl-skeleton" style="height:12px;width:45%;"></div></div>`;
            menu.style.display = 'block';

            debounceTimer = setTimeout(async () => {
                try {
                    const resp = await fetch(`${url}?q=${encodeURIComponent(q)}`);
                    const data = await resp.json();
                    if (!data.results || !data.results.length) {
                        menu.innerHTML = `<div class="px-3 py-2 small text-muted">No quick matches for "${q.replace(/</g, '&lt;')}"</div>`;
                        return;
                    }
                    menu.innerHTML = data.results.map((item) => `
                        <a href="${item.url}" class="dl-autocomplete-item">
                            <div>
                                <div class="fw-semibold">${item.title.replace(/</g, '&lt;')}</div>
                                <div class="small text-muted">${(item.author || 'Unknown Author').replace(/</g, '&lt;')}</div>
                            </div>
                            <span class="badge dl-badge-category">${(item.year || '').toString()}</span>
                        </a>
                    `).join('');
                } catch {
                    menu.style.display = 'none';
                }
            }, 220);
        });

        document.addEventListener('click', (e) => {
            if (!wrap.contains(e.target)) {
                menu.style.display = 'none';
            }
        });
    });
});
