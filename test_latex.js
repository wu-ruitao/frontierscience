// Test LaTeX processing logic - Full pipeline test
const fs = require('fs');

// Read actual data from research/test.jsonl
const lines = fs.readFileSync('research/test.jsonl', 'utf8').split('\n');
const data = JSON.parse(lines[4]);
const testStr = data.answer.substring(0, 800);

console.log('=== Original from JSON ===');
console.log(testStr);

let processed = testStr;
const citations = [];
const latexBlocks = [];

// Step 0: Protect citations
processed = processed.replace(/\\*\[(\d+(?:\s*,\s*\d+)*)\]\\*/g, (match, p1) => {
    citations.push(`[${p1}]`);
    return `%%CITATION_${citations.length - 1}%%`;
});

// Step 1a: bracket normalization
processed = processed.replace(/\\{2,}(\[|\])/g, (m, p1) => '\\' + p1);

// Step 1b: paren normalization  
processed = processed.replace(/\\{2,}(\(|\))/g, (m, p1) => '\\' + p1);

// Step 1c: command normalization
processed = processed.replace(/\\{2,}([a-zA-Z]+)/g, (m, p1) => '\\' + p1);

// Step 1d: underscore
processed = processed.replace(/\\+_/g, '_');

// Step 1e: caret
processed = processed.replace(/\\{2,}\^/g, '^');

console.log('\n=== After Step 1 (normalization) ===');
console.log(processed);

// Step 2: Extract LaTeX blocks
// Display math \[...\]
processed = processed.replace(/\\\[([\s\S]*?)\\\]/g, (match, p1) => {
    if (/^\s*\d+(\s*,\s*\d+)*\s*$/.test(p1)) {
        return `[${p1}]`;
    }
    latexBlocks.push({ type: 'display', content: p1 });
    console.log('Found display math:', JSON.stringify(p1.substring(0, 50)) + '...');
    return `%%LATEX_DISPLAY_${latexBlocks.length - 1}%%`;
});

// Malformed \[...\)
processed = processed.replace(/\\\[([\s\S]*?)\\\)/g, (match, p1) => {
    if (/^\s*\d+(\s*,\s*\d+)*\s*$/.test(p1)) {
        return `[${p1})`;
    }
    latexBlocks.push({ type: 'display', content: p1 });
    console.log('Found malformed display math:', JSON.stringify(p1.substring(0, 50)) + '...');
    return `%%LATEX_DISPLAY_${latexBlocks.length - 1}%%`;
});

// Inline math \(...\)
processed = processed.replace(/\\\(([\s\S]*?)\\\)/g, (match, p1) => {
    latexBlocks.push({ type: 'inline', content: p1 });
    console.log('Found inline math:', JSON.stringify(p1));
    return `%%LATEX_INLINE_${latexBlocks.length - 1}%%`;
});

console.log('\n=== After Step 2 (LaTeX extraction) ===');
console.log(processed);
console.log('\n=== Extracted LaTeX blocks ===');
latexBlocks.forEach((b, i) => console.log(i, b.type, ':', b.content.substring(0, 60) + '...'));
