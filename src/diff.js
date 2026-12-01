'use strict';

// Small line diff for `harness update --diff`. No dependencies and no git:
// it only has to show a person what an update changes, not produce a patch.

const MAX_CELLS = 4_000_000; // LCS table limit; bigger changes are shown as counts only

function lines(buf) {
  const text = buf.toString('utf8');
  if (text === '') return [];
  const out = text.split('\n');
  if (out[out.length - 1] === '') out.pop();
  return out;
}

// Changed lines between two texts, in file order: [{ sign: '-' | '+', text }].
// Returns null when the changed region is too large to compare line by line.
function changedLines(oldBuf, newBuf) {
  const a = lines(oldBuf);
  const b = lines(newBuf);
  let start = 0;
  while (start < a.length && start < b.length && a[start] === b[start]) start++;
  let endA = a.length;
  let endB = b.length;
  while (endA > start && endB > start && a[endA - 1] === b[endB - 1]) {
    endA--;
    endB--;
  }
  const x = a.slice(start, endA);
  const y = b.slice(start, endB);
  if (x.length * y.length > MAX_CELLS) return null;

  // Longest common subsequence, then walk it to list removed and added lines.
  const w = y.length + 1;
  const table = new Uint32Array((x.length + 1) * w);
  for (let i = x.length - 1; i >= 0; i--) {
    for (let j = y.length - 1; j >= 0; j--) {
      table[i * w + j] = x[i] === y[j]
        ? table[(i + 1) * w + j + 1] + 1
        : Math.max(table[(i + 1) * w + j], table[i * w + j + 1]);
    }
  }
  const out = [];
  let i = 0;
  let j = 0;
  while (i < x.length && j < y.length) {
    if (x[i] === y[j]) {
      i++;
      j++;
    } else if (table[(i + 1) * w + j] >= table[i * w + j + 1]) {
      out.push({ sign: '-', text: x[i++] });
    } else {
      out.push({ sign: '+', text: y[j++] });
    }
  }
  while (i < x.length) out.push({ sign: '-', text: x[i++] });
  while (j < y.length) out.push({ sign: '+', text: y[j++] });
  return out;
}

function lineCount(buf) {
  return lines(buf).length;
}

module.exports = { changedLines, lineCount };
