import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const {
  formatMinuteToReadable,
  formatBytes,
  formatTime,
  getRandomNumber,
} = require("../.test-dist/common.js");

test("formatMinuteToReadable formats minutes under and over an hour", () => {
  assert.equal(formatMinuteToReadable(45), "45m");
  assert.equal(formatMinuteToReadable(60), "1h 0m");
  assert.equal(formatMinuteToReadable(135), "2h 15m");
});

test("formatBytes formats zero and binary byte units", () => {
  assert.equal(formatBytes(0), "0 Bytes");
  assert.equal(formatBytes(1024), "1 KiB");
  assert.equal(formatBytes(1048576), "1 MiB");
});

test("formatTime formats mm:ss and hh:mm:ss", () => {
  assert.equal(formatTime(65), "01:05");
  assert.equal(formatTime(3661), "01:01:01");
});

test("getRandomNumber stays within [0, maxNumber)", () => {
  for (let i = 0; i < 20; i += 1) {
    const val = getRandomNumber(10);
    assert.ok(val >= 0 && val < 10);
  }
});
