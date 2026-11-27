const fs = require('fs');
const htmlContent = fs.readFileSync('SYS-AI-Platform.html', 'utf-8');
const scriptMatch = htmlContent.match(/<script>([\s\S]*?)<\/script>/);
let scriptContent = scriptMatch[1];

scriptContent = scriptContent.replace(
  /function setMode\(m\)\{[\s\S]*?\}/,
  'function setMode(m){}'
);

scriptContent = scriptContent.replace(
  /function showHR\(id\)\{[\s\S]*?\n\}/,
  'function showHR(id){ if((window as any).showHR) (window as any).showHR(id); }'
);

scriptContent = scriptContent.replace(
  /function candStep\(id\)\{[\s\S]*?\n\}/,
  'function candStep(id){ if((window as any).candStep) (window as any).candStep(id); }'
);

scriptContent = scriptContent.replace(
  /function makeDecision\(i,action,name\)\{[\s\S]*?\n\}/,
  'function makeDecision(i,action,name){ alert("Decision made for " + name); }'
);

scriptContent = scriptContent.replace(
  /document\.querySelectorAll\('#hrSidebar \.nav-item'\)\.forEach\(it=>\{[\s\S]*?\}\);/,
  ''
);

const finalContent = `// @ts-nocheck
export const legacyHelpers: any = (() => {
  ${scriptContent}

  return { HR, CAND };
})();
`;

fs.writeFileSync('frontend/src/lib/legacy-html.ts', finalContent);
console.log("Done");
