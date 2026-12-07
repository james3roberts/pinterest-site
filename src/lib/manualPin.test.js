import test from "node:test";
import assert from "node:assert/strict";
import { buildManualPinPackage, canManuallyPublishPin, extractPinterestPinId, isInformationalPin } from "./manualPin.js";

test("commercial Pins require a destination before manual upload", () => {
  const pin = { pin_type: "commercial", title: "Title", description: "Description", image_url: "https://example.com/pin.png" };
  assert.equal(canManuallyPublishPin(pin), false);
  assert.equal(canManuallyPublishPin({ ...pin, destination_url: "https://amazon.com/s?k=example" }), true);
});

test("informational Pins can be manually uploaded without a destination", () => {
  const pin = { pin_type: "informational", title: "Title", description: "Description", image_url: "https://example.com/pin.png" };
  assert.equal(isInformationalPin(pin), true);
  assert.equal(canManuallyPublishPin(pin), true);
  assert.equal(canManuallyPublishPin({ ...pin, image_url: null }), false);
});

test("manual package clearly labels a link-free informational Pin and its board", () => {
  assert.equal(
    buildManualPinPackage({ title: "Title", description: "Useful details", boardName: "Everyday Buying Guides", informational: true }),
    "Title\n\nUseful details\n\nDestination: No link (informational Pin)\n\nBoard: Everyday Buying Guides",
  );
});

test("daily informational slot takes precedence over a legacy pin type", () => {
  assert.equal(isInformationalPin({ pin_type: "commercial", daily_slot: "informational" }), true);
});

test("Pinterest Pin URL parser accepts only canonical Pinterest Pin URLs", () => {
  assert.equal(extractPinterestPinId("https://www.pinterest.com/pin/123456789/"), "123456789");
  assert.equal(extractPinterestPinId("https://pinterest.com/pin/987654321"), "987654321");
  assert.equal(extractPinterestPinId("https://evil.example/pin/123456789/"), null);
  assert.equal(extractPinterestPinId("javascript:alert(1)"), null);
  assert.equal(extractPinterestPinId("https://www.pinterest.com/pin/not-a-number/"), null);
});
