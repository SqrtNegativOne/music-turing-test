/**
 * share.js — Generates shareable results text for the Musical Turing Test.
 *
 * Creates a compact, emoji-rich summary that users can paste into
 * social media, Discord, or messaging apps.
 */

function generateShareText() {
  const totalRounds = state.rounds.length;
  const correctCount = state.rounds.filter(r => r.correct).length;
  const accuracy = totalRounds > 0 ? Math.round((correctCount / totalRounds) * 100) : 0;

  // Build the emoji grid — shows each round as a single character
  // ✓ = correct, ✗ = wrong, colored by whether the clip was AI or human
  const grid = state.rounds.map(r => {
    if (r.correct) return '🟩';
    return '🟥';
  }).join('');

  const lines = [
    '🎵 Musical Turing Test',
    '',
    `Score: ${state.score} | Accuracy: ${accuracy}% | Best streak: ${state.bestStreak}`,
    grid,
    '',
    'Can you tell AI music from human?',
  ];

  return lines.join('\n');
}

/**
 * Copy results to clipboard, with fallback for older browsers.
 */
async function copyShareText() {
  const text = generateShareText();

  try {
    await navigator.clipboard.writeText(text);
  } catch {
    // Fallback: create a temporary textarea
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    document.execCommand('copy');
    document.body.removeChild(ta);
  }

  // Show toast
  const toast = document.getElementById('share-toast');
  toast.classList.add('show');
  setTimeout(() => toast.classList.remove('show'), 2000);
}

// Bind share button — must wait for DOM
document.addEventListener('DOMContentLoaded', () => {
  const shareBtn = document.getElementById('btn-share');
  if (shareBtn) {
    shareBtn.addEventListener('click', copyShareText);
  }
});
