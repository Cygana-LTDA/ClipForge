// Moved to verticalad/renderer/site.cjs; this shortcut goes away with the ones of ../scripts/_movido.py,
// when the three machines are on the new version.
const target = require('path').join(__dirname, '../../../verticalad/renderer/site.cjs');
if (require.main === module) {
  process.argv[1] = target;                    // the new file is the program: its own `require.main` check holds
  require('module').runMain();
} else {
  module.exports = require(target);
}
