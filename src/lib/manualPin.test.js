import test from "node:test";
import assert from "node:assert/strict";
import { buildManualPinFields, buildManualPinPackage, canManuallyPublishPin, canRecordManualPublishPin, extractPinterestPinId, hasVerifiedPhotoProvenance, hasVerifiedOriginalArtworkProvenance, isInformationalPin, requiresDestinationConfirmation } from "./manualPin.js";

test("original JRC artwork provenance is recognized separately from licensed photos", () => {
  assert.equal(hasVerifiedOriginalArtworkProvenance("JRC Finds original Pin artwork v3: original topic illustration for Dog beds"), true);
  assert.equal(hasVerifiedOriginalArtworkProvenance("Photo: vector art"), false);
});

test("photo provenance requires CC0/PDM license and complete HTTPS attribution URLs", () => {
  const valid = "Photo: Dog Bed by Photographer (CC0; https://creativecommons.org/publicdomain/zero/1.0/); source https://example.test/photo; image https://cdn.example.test/photo.jpg";
  assert.equal(hasVerifiedPhotoProvenance(valid), true);
  assert.equal(hasVerifiedPhotoProvenance(valid.replace("CC0", "BY-NC")), false);
  assert.equal(hasVerifiedPhotoProvenance(valid.replace("https://example.test/photo", "http://example.test/photo")), false);
  assert.equal(hasVerifiedPhotoProvenance("Photo: vector art"), false);
});

test("commercial Pins require a destination before manual upload", () => {
  const pin = { pin_type: "commercial", title: "Title", description: "Description", image_url: "https://example.com/pin.png", photo_verified: true };
  assert.equal(canManuallyPublishPin(pin), false);
  assert.equal(canManuallyPublishPin({ ...pin, destination_url: "https://amazon.com/s?k=example" }), true);
});

test("destination confirmation is required for commercial Pins and informational Pins with links", () => {
  const informational = { pin_type: "informational" };
  const commercial = { pin_type: "commercial" };
  assert.equal(requiresDestinationConfirmation(informational, ""), false);
  assert.equal(requiresDestinationConfirmation(informational, "https://example.com"), true);
  assert.equal(requiresDestinationConfirmation(commercial, "https://example.com"), true);
  assert.equal(requiresDestinationConfirmation(commercial, ""), true);
});

test("manual upload rejects non-HTTPS images and destinations", () => {
  const base = {
    pin_type: "commercial", title: "Title", description: "Description",
    image_url: "https://example.com/pin.png",
    destination_url: "https://example.com/product",
    photo_verified: true,
  };
  assert.equal(canManuallyPublishPin({ ...base, image_url: "http://example.com/pin.png" }), false);
  assert.equal(canManuallyPublishPin({ ...base, destination_url: "javascript:alert(1)" }), false);
  assert.equal(canManuallyPublishPin({ ...base, destination_url: "https://user:pass@example.com/product" }), false);
});

test("informational manual upload allows no destination but validates one when supplied", () => {
  const base = {
    pin_type: "informational", title: "Title", description: "Description",
    image_url: "https://example.com/pin.png",
    photo_verified: true,
  };
  assert.equal(canManuallyPublishPin(base), true);
  assert.equal(canManuallyPublishPin({ ...base, destination_url: "https://example.com/reference" }), true);
  assert.equal(canManuallyPublishPin({ ...base, destination_url: "javascript:alert(1)" }), false);
});

test("informational Pins can be manually uploaded without a destination", () => {
  const pin = { pin_type: "informational", title: "Title", description: "Description", image_url: "https://example.com/pin.png", photo_verified: true };
  assert.equal(isInformationalPin(pin), true);
  assert.equal(canManuallyPublishPin(pin), true);
  assert.equal(canManuallyPublishPin({ ...pin, image_url: null }), false);
});

test("manual package includes title, description, hashtags, destination, and board", () => {
  const result = buildManualPinPackage({
    title: "Insulated Lunch Bags",
    description: "Compare the details before choosing.",
    keywords: ["insulated lunch bags", "buying guide"],
    destinationUrl: "https://example.com/lunch-bags",
    boardName: "Everyday Buying Guides",
  });
  assert.ok(result.includes(`TITLE
Insulated Lunch Bags`));
  assert.ok(result.includes(`DESCRIPTION
Compare the details before choosing.`));
  assert.ok(result.includes(`HASHTAGS
#insulated #lunch #bags`));
  assert.ok(result.includes(`DESTINATION
https://example.com/lunch-bags`));
  assert.ok(result.includes(`BOARD
Everyday Buying Guides`));
});

test("manual Pin fields can be copied one at a time for the Pinterest form", () => {
  const fields = buildManualPinFields({
    title: "Insulated Lunch Bags",
    description: "Compare the details before choosing.",
    keywords: ["insulated lunch bags", "buying guide"],
    destinationUrl: "https://example.com/lunch-bags",
    boardName: "Kitchen Finds",
  });
  assert.equal(fields.title, "Insulated Lunch Bags");
  assert.equal(fields.description, "Compare the details before choosing.");
  assert.equal(fields.hashtags, "#insulated #lunch #bags");
  assert.equal(fields.destination, "https://example.com/lunch-bags");
  assert.equal(fields.boardName, "Kitchen Finds");
});

test("manual package clearly labels a link-free informational Pin", () => {
  const result = buildManualPinPackage({
    title: "Title", description: "Useful details",
    boardName: "Everyday Buying Guides", informational: true,
  });
  assert.ok(result.includes(`DESTINATION
No link (informational Pin)`));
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

// Regression coverage for the editable manual-upload copy package.


test("manual hashtags use product keywords rather than generic headline words", () => {
  const fields = buildManualPinFields({
    title: "Common socks for men Buying Mistakes to Avoid",
    keywords: ["socks for men", "tips", "shopping guide"],
    informational: true,
  });
  assert.equal(fields.hashtags, "#socks #men");
  assert.doesNotMatch(fields.hashtags, /common|mistakes|avoid|shopping|guide|tips/);
});


test("manual publishing accepts verified original JRC artwork", () => {
  const pin = { pin_type: "informational", title: "Title", description: "Description", image_url: "https://example.com/pin.png", artwork_verified: true };
  assert.equal(canManuallyPublishPin(pin), true);
  assert.equal(canManuallyPublishPin({ ...pin, artwork_verified: false }), false);
});

test("manual publishing rejects image URLs without verified photo provenance", () => {
  const pin = { pin_type: "informational", title: "Title", description: "Description", image_url: "https://example.com/pin.png" };
  assert.equal(canManuallyPublishPin(pin), false);
  assert.equal(canManuallyPublishPin({ ...pin, photo_verified: false }), false);
});

test("manual publishing can only be recorded after the Pin is approved", () => {
  const base = {
    title: "A useful reference",
    description: "Compare the details before choosing.",
    image_url: "https://example.com/pin.png",
    pin_type: "informational",
    photo_verified: true,
  };
  assert.equal(canRecordManualPublishPin({ ...base, status: "draft" }), false);
  assert.equal(canRecordManualPublishPin({ ...base, status: "ready" }), true);
  assert.equal(canRecordManualPublishPin({ ...base, status: "manual_published" }), false);
});


import { isUsableDailyPinDraft } from "./pinQuality.js";

test("informational copy quality gate accepts market-specific useful copy", () => {
  const pin = {
    title: "Sunglasses Lens Features Worth Comparing Before You Choose",
    description: "Compare sunglasses lens features, frame fit, UV protection, and everyday comfort before choosing a pair. These practical details help narrow the options for driving, outdoor use, and daily wear.",
    creative_angle: "Buying considerations — sunglasses",
    keywords: ["sunglasses", "lens features"],
  };
  assert.equal(isUsableDailyPinDraft(pin), true);
});

test("informational copy quality gate rejects short, generic, or mismatched drafts", () => {
  const base = {
    title: "Sunglasses",
    description: "A short generic description that does not provide enough useful information about this market or explain what readers should compare before choosing a product.",
    creative_angle: "Buying considerations — sunglasses",
    keywords: ["sunglasses"],
  };
  assert.equal(isUsableDailyPinDraft(base), false);
  assert.equal(isUsableDailyPinDraft({
    ...base,
    title: "Useful Eyewear Buying Details to Compare Before Choosing",
    description: "Review frame fit, lens materials, UV protection, and comfort before choosing eyewear. Compare these practical considerations for everyday use and different outdoor conditions.",
  }), false);
});

test("informational copy quality gate rejects platform noise and empty keywords", () => {
  const base = {
    title: "Sunglasses Lens Features Worth Comparing Before You Choose",
    description: "Compare sunglasses lens features, frame fit, UV protection, and everyday comfort before choosing a pair. These practical details help narrow the options for driving, outdoor use, and daily wear.",
    creative_angle: "Buying considerations — sunglasses reviews",
    keywords: ["sunglasses"],
  };
  assert.equal(isUsableDailyPinDraft(base), false);
  assert.equal(isUsableDailyPinDraft({ ...base, creative_angle: "Buying considerations — sunglasses", keywords: [] }), false);
});
