/**
 * game.js — Core game logic for the Musical Turing Test.
 *
 * Architecture:
 *   - State machine with 3 screens: PLAYING → REVEAL → RESULTS
 *   - Songs loaded from static songs.json, shuffled once per session
 *   - Fisher-Yates shuffle ensures uniform randomness
 *   - Betting system: start with 1000 pts, bet 100–ALL IN each round
 *   - Score, accuracy, and streak tracked in a simple state object
 */

// ═══════════════════════════════════════════════
// Game State
// ═══════════════════════════════════════════════

const STARTING_SCORE = 1000;
const MIN_BET = 100;
const BET_STEP = 50;

const state = {
  songs: [],          // Full song library (loaded from JSON)
  queue: [],          // Shuffled play order for this session
  currentIndex: 0,    // Position in the queue
  score: STARTING_SCORE,
  streak: 0,
  bestStreak: 0,
  rounds: [],         // History of each round played: { song, guess, correct, points, bet }
};

// ═══════════════════════════════════════════════
// Constants
// ═══════════════════════════════════════════════

const RING_CIRCUMFERENCE = 2 * Math.PI * 62; // ~389.56, matches SVG circle r=62

// ═══════════════════════════════════════════════
// DOM References
// ═══════════════════════════════════════════════

const $ = (sel) => document.querySelector(sel);

const dom = {
  // Screens
  screenPlaying: $('#screen-playing'),
  screenReveal:  $('#screen-reveal'),
  screenResults: $('#screen-results'),

  // Playing screen
  roundCounter:    $('#round-counter'),
  accuracyDisplay: $('#accuracy-display'),
  scoreValue:      $('#score-value'),
  scoreDelta:      $('#score-delta'),
  playBtn:         $('#play-btn'),
  iconPlay:        $('#icon-play'),
  iconPause:       $('#icon-pause'),
  progressRingFill: $('#progress-ring-fill'),
  replayBtn:       $('#replay-btn'),
  audio:           $('#audio-el'),
  betSection:   $('#bet-section'),
  betSlider:    $('#bet-slider'),
  betText:      $('#bet-text'),
  betMaxLabel:  $('#bet-max-label'),
  betForced:    $('#bet-forced'),
  btnHuman:        $('#btn-human'),
  btnAi:           $('#btn-ai'),
  streakDisplay:   $('#streak-display'),

  // Reveal screen
  revealRoundCounter: $('#reveal-round-counter'),
  revealAccuracy:     $('#reveal-accuracy'),
  revealScoreValue:   $('#reveal-score-value'),
  resultIndicator:    $('#result-indicator'),
  revealSource:       $('#reveal-source'),
  revealDetails:      $('#reveal-details'),
  revealScoreChange:  $('#reveal-score-change'),
  btnNext:            $('#btn-next'),
  btnDone:            $('#btn-done'),

  // Results screen
  finalScore:    $('#final-score'),
  finalAccuracy: $('#final-accuracy'),
  finalStreak:   $('#final-streak'),
  finalRounds:   $('#final-rounds'),
  roundBreakdown: $('#round-breakdown'),
  btnShare:      $('#btn-share'),
  btnPlayAgain:  $('#btn-play-again'),
  shareToast:    $('#share-toast'),
};

// ═══════════════════════════════════════════════
// Initialization
// ═══════════════════════════════════════════════

async function init() {
  try {
    const resp = await fetch('data/songs.json');
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    state.songs = await resp.json();
  } catch (e) {
    console.error('Failed to load songs.json:', e);
    return;
  }

  if (state.songs.length === 0) {
    console.warn('No songs available in songs.json');
    return;
  }

  startNewSession();
  bindEvents();
}

function startNewSession() {
  state.queue = balancedShuffle(state.songs);
  state.currentIndex = 0;
  state.score = STARTING_SCORE;
  state.streak = 0;
  state.bestStreak = 0;
  state.rounds = [];
  loadRound();
}

// ═══════════════════════════════════════════════
// Shuffle — balanced AI/human alternation
// ═══════════════════════════════════════════════

/**
 * Creates a play queue that roughly alternates between AI and human clips.
 *
 * Strategy:
 *   1. Separate songs into AI and human pools
 *   2. Shuffle each pool independently (Fisher-Yates)
 *   3. Interleave them, picking randomly from each pool
 *
 * This prevents runs of 5+ AI or 5+ human clips in a row,
 * which would make the game feel unfair or predictable.
 */
function balancedShuffle(songs) {
  const ai = songs.filter(s => s.source === 'ai');
  const human = songs.filter(s => s.source === 'human');
  fisherYatesShuffle(ai);
  fisherYatesShuffle(human);

  const result = [];
  let aiIdx = 0, humanIdx = 0;

  while (aiIdx < ai.length || humanIdx < human.length) {
    // If one pool is empty, drain the other
    if (aiIdx >= ai.length) { result.push(human[humanIdx++]); continue; }
    if (humanIdx >= human.length) { result.push(ai[aiIdx++]); continue; }
    // 50/50 coin flip for which pool to draw from
    if (Math.random() < 0.5) {
      result.push(ai[aiIdx++]);
    } else {
      result.push(human[humanIdx++]);
    }
  }

  return result;
}

function fisherYatesShuffle(arr) {
  for (let i = arr.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [arr[i], arr[j]] = [arr[j], arr[i]];
  }
}

// ═══════════════════════════════════════════════
// Round Management
// ═══════════════════════════════════════════════

function currentSong() {
  return state.queue[state.currentIndex];
}

function loadRound() {
  const song = currentSong();
  if (!song) {
    showResults();
    return;
  }

  // Update UI
  showScreen('playing');
  updateHeader();

  // Reset audio player
  dom.audio.src = song.file;
  dom.audio.currentTime = 0;
  dom.progressRingFill.style.strokeDashoffset = RING_CIRCUMFERENCE;
  showPlayIcon(true);

  // Configure bet slider for this round
  updateBetUI();

  // Enable guess buttons
  dom.btnHuman.disabled = false;
  dom.btnAi.disabled = false;
}

function handleGuess(guess) {
  // Guard against double-clicks / rapid keyboard presses
  if (dom.btnHuman.disabled) return;
  dom.btnHuman.disabled = true;
  dom.btnAi.disabled = true;

  const song = currentSong();
  const bet = getCurrentBet();
  const isCorrect = guess === song.source;

  // ── Scoring ──
  // Correct: +bet + streak bonus
  // Wrong:   −bet
  // Streak:  +25 per consecutive correct (starts on 2nd)
  let points;
  if (isCorrect) {
    state.streak++;
    if (state.streak > state.bestStreak) state.bestStreak = state.streak;
    const streakBonus = (state.streak - 1) * 25;
    points = bet + streakBonus;
  } else {
    state.streak = 0;
    points = -bet;
  }

  state.score += points;

  // Record round
  state.rounds.push({
    song,
    guess,
    correct: isCorrect,
    points,
    bet,
  });

  // Stop audio
  dom.audio.pause();

  // Show reveal
  showReveal(song, isCorrect, points, guess, bet);
}

// ═══════════════════════════════════════════════
// Betting
// ═══════════════════════════════════════════════

/**
 * Returns the current bet amount.
 * If score < MIN_BET, the player is forced to bet MIN_BET (no slider).
 * Otherwise, reads the slider value.
 */
function getCurrentBet() {
  if (state.score < MIN_BET) return MIN_BET;
  return parseInt(dom.betSlider.value, 10);
}

/**
 * Configures the bet slider (or hides it) based on current score.
 *
 * Score >= MIN_BET: show slider, range [MIN_BET … score], step BET_STEP
 * Score < MIN_BET:  hide slider, show forced-bet label
 */
function updateBetUI() {
  if (state.score < MIN_BET) {
    // Not enough to choose — forced bet
    dom.betSection.style.display = 'none';
    dom.betForced.style.display = 'block';
  } else {
    dom.betSection.style.display = 'block';
    dom.betForced.style.display = 'none';

    dom.betSlider.min = MIN_BET;
    dom.betSlider.max = state.score;
    dom.betSlider.step = BET_STEP;
    dom.betSlider.value = MIN_BET;
    dom.betMaxLabel.textContent = state.score >= MIN_BET * 2 ? 'ALL IN' : MIN_BET;
    updateBetText();
  }
}

/**
 * Updates the bet display text. Shows "ALL IN!" when slider is at max.
 */
function updateBetText() {
  const val = parseInt(dom.betSlider.value, 10);
  const max = parseInt(dom.betSlider.max, 10);
  if (val >= max) {
    dom.betText.textContent = 'ALL IN!';
    dom.betText.classList.add('all-in');
  } else {
    dom.betText.textContent = val;
    dom.betText.classList.remove('all-in');
  }
}

// ═══════════════════════════════════════════════
// Reveal Screen
// ═══════════════════════════════════════════════

function showReveal(song, isCorrect, points, guess, bet) {
  showScreen('reveal');
  updateRevealHeader();

  // Result indicator
  dom.resultIndicator.textContent = isCorrect ? '✓ CORRECT' : '✗ WRONG';
  dom.resultIndicator.className = 'result-indicator ' + (isCorrect ? 'correct' : 'wrong');

  // Source badge
  const isHuman = song.source === 'human';
  dom.revealSource.textContent = isHuman
    ? '🎸 This was made by a Human'
    : '🤖 This was AI-generated';
  dom.revealSource.className = 'reveal-source ' + song.source;

  // Details card
  const reveal = song.reveal || {};
  let detailsHTML = '';

  if (isHuman) {
    if (reveal.artist) detailsHTML += detailRow('Artist', reveal.artist);
    if (reveal.title) detailsHTML += detailRow('Title', reveal.title);
    if (reveal.album) detailsHTML += detailRow('Album', reveal.album);
  } else {
    if (reveal.model) detailsHTML += detailRow('Model', reveal.model);
  }
  if (reveal.caption) detailsHTML += detailRow('Description', reveal.caption);
  detailsHTML += detailRow('Genre', song.genre);
  detailsHTML += detailRow('Your bet', bet);
  detailsHTML += detailRow('You guessed', guess === 'human' ? '🎸 Human' : '🤖 AI');

  dom.revealDetails.innerHTML = detailsHTML;

  // Score change
  const prefix = points >= 0 ? '+' : '';
  dom.revealScoreChange.textContent = prefix + points;
  dom.revealScoreChange.className = 'reveal-score-change ' + (points >= 0 ? 'positive' : 'negative');

  // Flash effect on the card
  dom.screenReveal.classList.remove('flash-correct', 'flash-wrong');
  void dom.screenReveal.offsetWidth; // Force reflow to re-trigger animation
  dom.screenReveal.classList.add(isCorrect ? 'flash-correct' : 'flash-wrong');
}

function detailRow(label, value) {
  return `<div class="detail-row">
    <span class="detail-label">${label}</span>
    <span class="detail-value">${value}</span>
  </div>`;
}

function advanceRound() {
  state.currentIndex++;
  loadRound();
}

// ═══════════════════════════════════════════════
// Results Screen
// ═══════════════════════════════════════════════

function showResults() {
  showScreen('results');

  const totalRounds = state.rounds.length;
  const correctCount = state.rounds.filter(r => r.correct).length;
  const accuracy = totalRounds > 0 ? Math.round((correctCount / totalRounds) * 100) : 0;

  dom.finalScore.textContent = state.score;
  dom.finalAccuracy.textContent = accuracy + '%';
  dom.finalStreak.textContent = state.bestStreak;
  dom.finalRounds.textContent = totalRounds;

  // Round breakdown — mini cards
  dom.roundBreakdown.innerHTML = state.rounds.map((r, i) => {
    const prefix = r.points >= 0 ? '+' : '';
    const pointsClass = r.points >= 0 ? 'positive' : 'negative';
    const correctClass = r.correct ? 'correct' : 'wrong';
    const actual = r.song.source === 'human' ? '🎸' : '🤖';
    const guessIcon = r.guess === 'human' ? '🎸' : '🤖';
    const mark = r.correct ? '✓' : '✗';

    return `<div class="round-mini-card ${correctClass}">
      <span class="round-num">${i + 1}</span>
      <span class="round-genre">${r.song.genre}</span>
      <span class="round-answer">${mark} ${actual} → guessed ${guessIcon}</span>
      <span class="round-bet">bet ${r.bet}</span>
      <span class="round-points ${pointsClass}">${prefix}${r.points}</span>
    </div>`;
  }).join('');
}

// ═══════════════════════════════════════════════
// Audio Player
// ═══════════════════════════════════════════════

function togglePlay() {
  if (dom.audio.paused) {
    dom.audio.play().catch(() => {}); // Catch autoplay rejection
  } else {
    dom.audio.pause();
  }
}

function showPlayIcon(showPlay) {
  dom.iconPlay.style.display = showPlay ? 'block' : 'none';
  dom.iconPause.style.display = showPlay ? 'none' : 'block';
}

function updateProgress() {
  if (!dom.audio.duration) return;
  const pct = dom.audio.currentTime / dom.audio.duration;
  dom.progressRingFill.style.strokeDashoffset = RING_CIRCUMFERENCE * (1 - pct);
}

// ═══════════════════════════════════════════════
// UI Helpers
// ═══════════════════════════════════════════════

function showScreen(name) {
  dom.screenPlaying.classList.remove('active');
  dom.screenReveal.classList.remove('active');
  dom.screenResults.classList.remove('active');

  if (name === 'playing') dom.screenPlaying.classList.add('active');
  if (name === 'reveal')  dom.screenReveal.classList.add('active');
  if (name === 'results') dom.screenResults.classList.add('active');
}

function updateHeader() {
  const roundNum = state.currentIndex + 1;
  const correct = state.rounds.filter(r => r.correct).length;
  const total = state.rounds.length;

  dom.roundCounter.textContent = `Round ${roundNum}`;
  dom.accuracyDisplay.textContent = `${correct}/${total} correct`;
  dom.scoreValue.textContent = state.score;

  // Streak display
  if (state.streak >= 2) {
    dom.streakDisplay.textContent = `🔥 ${state.streak} streak`;
  } else {
    dom.streakDisplay.textContent = '';
  }
}

function updateRevealHeader() {
  const roundNum = state.currentIndex + 1;
  const correct = state.rounds.filter(r => r.correct).length;
  const total = state.rounds.length;

  dom.revealRoundCounter.textContent = `Round ${roundNum}`;
  dom.revealAccuracy.textContent = `${correct}/${total} correct`;
  dom.revealScoreValue.textContent = state.score;
}

function showScoreDelta(points) {
  const prefix = points >= 0 ? '+' : '';
  dom.scoreDelta.textContent = prefix + points;
  dom.scoreDelta.className = 'score-delta show ' + (points >= 0 ? 'positive' : 'negative');
  setTimeout(() => {
    dom.scoreDelta.classList.remove('show');
  }, 1200);
}


// ═══════════════════════════════════════════════
// Event Binding
// ═══════════════════════════════════════════════

function bindEvents() {
  // Audio controls
  dom.playBtn.addEventListener('click', togglePlay);
  dom.audio.addEventListener('play', () => showPlayIcon(false));
  dom.audio.addEventListener('pause', () => showPlayIcon(true));
  dom.audio.addEventListener('timeupdate', updateProgress);
  dom.audio.addEventListener('ended', () => showPlayIcon(true));
  dom.replayBtn.addEventListener('click', () => {
    dom.audio.currentTime = 0;
    dom.audio.play().catch(() => {});
  });

  // Bet slider
  dom.betSlider.addEventListener('input', updateBetText);

  // Guess buttons
  dom.btnHuman.addEventListener('click', () => handleGuess('human'));
  dom.btnAi.addEventListener('click', () => handleGuess('ai'));

  // Reveal actions
  dom.btnNext.addEventListener('click', advanceRound);
  dom.btnDone.addEventListener('click', showResults);

  // Results actions
  dom.btnPlayAgain.addEventListener('click', () => {
    startNewSession();
  });

  // Keyboard shortcuts
  document.addEventListener('keydown', (e) => {
    // Only when playing screen is active
    if (dom.screenPlaying.classList.contains('active')) {
      if (e.code === 'Space') { e.preventDefault(); togglePlay(); }
      if (e.code === 'KeyH' || e.code === 'ArrowLeft') { handleGuess('human'); }
      if (e.code === 'KeyA' || e.code === 'ArrowRight') { handleGuess('ai'); }
    }
    // When reveal screen is active
    if (dom.screenReveal.classList.contains('active')) {
      if (e.code === 'Space' || e.code === 'Enter') { e.preventDefault(); advanceRound(); }
      if (e.code === 'Escape') { showResults(); }
    }
  });
}

// ═══════════════════════════════════════════════
// Start
// ═══════════════════════════════════════════════

document.addEventListener('DOMContentLoaded', init);
