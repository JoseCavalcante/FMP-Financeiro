/**
 * dashboard.js
 * Lógica interativa do Dashboard FMP Financial CloudFlame
 */

/* ── Constantes ──────────────────────────────────────────────────────────── */
const CORES = [
    '#6366f1', '#22d3ee', '#f59e0b', '#f43f5e', '#a78bfa',
    '#34d399', '#fb923c', '#60a5fa', '#e879f9', '#4ade80',
];
const CHART_CONFIG_BASE = {
    type: 'line',
    options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: 'index', intersect: false },
        plugins: {
            legend: {
                labels: {
                    color: '#94a3b8',
                    boxWidth: 18,
                    padding: 18,
                    font: { family: "'Inter', sans-serif", size: 12, weight: '600' },
                },
            },
            tooltip: {
                backgroundColor: 'rgba(15, 21, 37, 0.92)',
                borderColor: 'rgba(99,102,241,0.3)',
                borderWidth: 1,
                padding: 12,
                titleColor: '#e2e8f0',
                bodyColor: '#94a3b8',
                titleFont: { family: "'Inter', sans-serif", weight: '700', size: 13 },
                bodyFont: { family: "'Inter', sans-serif", size: 12 },
                callbacks: {
                    label: ctx => ` ${ctx.dataset.label}: ${ctx.parsed.y.toFixed(2)}`,
                },
            },
        },
        scales: {
            x: {
                grid: { color: 'rgba(255,255,255,0.04)' },
                ticks: { color: '#64748b', font: { size: 11 }, maxTicksLimit: 10 },
            },
            y: {
                grid: { color: 'rgba(255,255,255,0.04)' },
                ticks: {
                    color: '#64748b',
                    font: { size: 11 },
                    callback: v => v.toFixed(1),
                },
            },
        },
        elements: {
            line: { tension: 0.35, borderWidth: 2.5 },
            point: { radius: 0, hoverRadius: 5, hoverBorderWidth: 2 },
        },
    },
};

/* ── Estado global ───────────────────────────────────────────────────────── */
let chartInstance = null;
let dadosGlobais = {};

/* ── Utilitários de UI ───────────────────────────────────────────────────── */
function mostrar(id) {
    const el = document.getElementById(id);
    if (el) el.style.display = '';
}
function ocultar(id) {
    const el = document.getElementById(id);
    if (el) el.style.display = 'none';
}
function mostrarErro(msg) {
    const el = document.getElementById('chart-error-msg');
    if (el) el.textContent = msg;
    mostrar('chart-error');
    ocultar('chart-card');
    ocultar('summary-card');
    ocultar('loading-state');
}

/* ── Callback ao mudar chip ─────────────────────────────────────────────── */
function onChipChange() {
    // Lógica de contagem de métricas removida
}

/* ── Período ────────────────────────────────────────────────────────────── */
// function atualizarPeriodoLabel foi removida


/* ── Seleção ─────────────────────────────────────────────────────────────── */
function obterSelecionados() {
    return Array.from(document.querySelectorAll('.chip-input:checked')).map(c => c.value);
}

function limparSelecao() {
    document.querySelectorAll('.chip-input:checked').forEach(c => { c.checked = false; });
    onChipChange();
    ocultar('chart-card');
    ocultar('summary-card');
    ocultar('chart-error');
    ocultar('loading-state');
    mostrar('empty-state');
}

/* ── Carga principal do gráfico ─────────────────────────────────────────── */
async function carregarGrafico() {
    const symbols = obterSelecionados();
    if (symbols.length === 0) {
        mostrarErro('Selecione pelo menos um ativo antes de carregar o gráfico.');
        return;
    }

    const dias = document.getElementById('select-dias')?.value || '365';
    const btn = document.getElementById('btn-carregar');

    // Estado: carregando
    ocultar('chart-error');
    ocultar('chart-card');
    ocultar('summary-card');
    ocultar('empty-state');
    mostrar('loading-state');
    if (btn) btn.disabled = true;

    try {
        const url = `/api/prices/multi?symbols=${symbols.join(',')}&dias=${dias}`;
        const resp = await fetch(url);
        const json = await resp.json();

        if (!resp.ok || json.erro) {
            mostrarErro(json.erro || 'Erro ao buscar dados do servidor.');
            return;
        }

        dadosGlobais = json.series || {};
        renderizarGrafico(dadosGlobais, dias);
        renderizarTabela(dadosGlobais);
        // atualizarMetricas removida

        ocultar('loading-state');
        mostrar('chart-card');
        mostrar('summary-card');

    } catch (err) {
        mostrarErro('Falha na requisição: ' + err.message);
    } finally {
        if (btn) btn.disabled = false;
    }
}

/* ── Renderiza gráfico Chart.js ─────────────────────────────────────────── */
function renderizarGrafico(series, dias) {
    const simbolos = Object.keys(series);
    if (!simbolos.length) return;

    // Extrair datas da primeira série (assumir alinhamento)
    const labels = series[simbolos[0]].map(p => p.date);

    const datasets = simbolos.map((sym, i) => {
        const cor = CORES[i % CORES.length];
        return {
            label: sym,
            data: series[sym].map(p => p.normalizado),  // campo correto da API
            borderColor: cor,
            backgroundColor: cor + '15',
            fill: false,
            pointBackgroundColor: cor,
        };
    });

    // Destruir instância anterior
    if (chartInstance) { chartInstance.destroy(); chartInstance = null; }

    const canvas = document.getElementById('grafico-precos');
    if (!canvas) return;

    const config = JSON.parse(JSON.stringify(CHART_CONFIG_BASE));
    config.data = { labels, datasets };

    chartInstance = new Chart(canvas, config);

    // Atualizar título
    const titulo = document.getElementById('chart-title');
    if (titulo) {
        const diasNum = parseInt(dias);
        const periodo = diasNum <= 90 ? '3 meses' : diasNum <= 180 ? '6 meses' : diasNum <= 365 ? '1 ano' : '2 anos';
        titulo.textContent = `Performance Relativa — ${periodo}`;
    }
}

/* ── Métricas de topo ───────────────────────────────────────────────────── */
// function atualizarMetricas foi removida


/* ── Tabela de resumo ───────────────────────────────────────────────────── */
function renderizarTabela(series) {
    const tbody = document.getElementById('resumo-body');
    if (!tbody) return;
    tbody.innerHTML = '';

    const simbolos = Object.keys(series);

    simbolos.forEach(sym => {
        const pontos = series[sym];
        if (!pontos || !pontos.length) return;

        const ultimo = pontos[pontos.length - 1];
        const varPct = ((ultimo.normalizado ?? 100) - 100).toFixed(2);
        const cls = parseFloat(varPct) > 0 ? 'td-positive' : parseFloat(varPct) < 0 ? 'td-negative' : 'td-neutral';
        const sinal = parseFloat(varPct) > 0 ? '+' : '';
        const badge = parseFloat(varPct) > 0 ? '▲' : parseFloat(varPct) < 0 ? '▼' : '—';

        const tr = document.createElement('tr');
        tr.innerHTML = `
      <td class="td-symbol">${sym}</td>
      <td>${ultimo.date}</td>
      <td>${ultimo.close ? ultimo.close.toFixed(2) : '—'}</td>
      <td class="${cls}">${badge} ${sinal}${varPct}%</td>
      <td>${(ultimo.normalizado ?? 100).toFixed(2)}</td>
    `;
        tbody.appendChild(tr);
    });
}

/* ── Exportar CSV ────────────────────────────────────────────────────────── */
function exportarCSV() {
    const simbolos = Object.keys(dadosGlobais);
    if (!simbolos.length) return;

    const linhas = ['Data,' + simbolos.join(',')];
    const datas = dadosGlobais[simbolos[0]].map(p => p.date);

    datas.forEach((data, i) => {
        const vals = simbolos.map(s => ((dadosGlobais[s][i]?.normalizado) ?? '').toString().slice(0, 8));
        linhas.push(data + ',' + vals.join(','));
    });

    const blob = new Blob([linhas.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = Object.assign(document.createElement('a'), {
        href: url, download: `fmp_dashboard_${new Date().toISOString().slice(0, 10)}.csv`,
    });
    a.click();
    URL.revokeObjectURL(url);
}

/* ── Inicialização ──────────────────────────────────────────────────────── */
document.addEventListener('DOMContentLoaded', () => {
    onChipChange();
});
