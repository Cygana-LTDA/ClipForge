// The Chrome or the Edge of this machine: the one CHROME_PATH names, and then the first of browsers.json that is installed.
// The list is there once, in the order they are tried; browser.py reads it too.
'use strict';
const fs = require('fs');
const { paths } = require('./browsers.json');

/** The path of the browser, or undefined: each program says in its own words that there is none. */
exports.findBrowser = () => [process.env.CHROME_PATH, ...paths].find(p => p && fs.existsSync(p));
