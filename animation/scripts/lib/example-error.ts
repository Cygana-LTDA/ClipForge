/** A setup problem (missing browser, document, option): the tools print it and exit with 2. */
export class ExampleError extends Error {}

/** Runs a command line tool: its result is the exit code, a setup problem prints only its message. */
export function runTool(main: () => number | Promise<number>): void {
  Promise.resolve()
    .then(main)
    .then(
      (code) => {
        process.exitCode = code;
      },
      (error) => {
        // node:util parseArgs refuses an unknown or incomplete option with this family of codes.
        const known = error instanceof ExampleError || String(error?.code).startsWith('ERR_PARSE_ARGS');
        console.error(known ? error.message : error);
        process.exitCode = 2;
      },
    );
}
