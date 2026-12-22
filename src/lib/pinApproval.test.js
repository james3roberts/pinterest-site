import test from "node:test";
import assert from "node:assert/strict";
import { validatePinForApproval } from "./pinApproval.js";

const base = {
  title: "A useful reference",
  description: "Save these tips for later.",
  imageUrl: "https://cdn.example/pin.png",
  photoVerified: true,
};

test("approval rejects an image without verified photo provenance", () => {
  assert.ok(validatePinForApproval({ ...base, photoVerified: false, destinationUrl: "", informational: true }).some((error) => error.includes("licensed photo")));
});

test("commercial Pin approval requires a destination", () => {
  assert.ok(validatePinForApproval({ ...base, destinationUrl: "" }).some((error) => error.includes("destination")));
});

test("informational Pin approval allows no destination", () => {
  assert.deepEqual(validatePinForApproval({ ...base, destinationUrl: "", informational: true }), []);
});

test("informational Pin approval validates a destination when one is supplied", () => {
  assert.ok(validatePinForApproval({ ...base, destinationUrl: "javascript:alert(1)", informational: true }).some((error) => error.includes("destination")));
});

test("informational Pin approval accepts verified original JRC artwork", () => {
  assert.deepEqual(validatePinForApproval({ ...base, photoVerified: false, artworkVerified: true, destinationUrl: "", informational: true }), []);
});
