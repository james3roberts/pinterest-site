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

test("manual package includes editable title, description, hashtags, destination, and board sections", () => {
  const result = buildManualPinPackage({
    title: "Insulated Lunch Bags",
    description: "Compare the details before choosing.",
    keywords: ["insulated lunch bags", "buying guide"],
    destinationUrl: "https://example.com/lunch-bags",
    boardName: "Everyday Buying Guides",
  });
  assert.ok(result.includes("TITLE\\nInsulated Lunch Bags"));
  assert.ok(result.includes("DESCRIPTION\\nCompare the details before choosing."));
  assert.ok(result.includes("HASHTAGS\\n#insulated #lunch #bags"));
  assert.ok(result.includes("DESTINATION\\nhttps://example.com/lunch-bags"));
  assert.ok(result.includes("BOARD\\nEveryday Buying Guides"));
});

test("manual package clearly labels a link-free informational Pin", () => {
  const result = buildManualPinPackage({
    title: "Title", description: "Useful details",
    boardName: "Everyday Buying Guides", informational: true,
  });
  assert.ok(result.includes("DESTINATION\\nNo link (informational Pin)"));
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
