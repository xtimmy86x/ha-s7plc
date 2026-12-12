// @vitest-environment jsdom
import { afterEach, beforeAll, expect, test } from "vitest";
import { createEntry, createPanel, installPanel } from "./panel-fixture.js";

beforeAll(() => { globalThis.requestAnimationFrame = cb => cb(); installPanel(); });
afterEach(() => { document.body.replaceChildren(); localStorage.clear(); });

test("creates RGBW, reopens it and removes unused fields when changing mode", () => {
  const entry = createEntry();
  const original = { uid: "dmx", state_address: "DB1,X0.0", brightness_state_address: "DB1,B1" };
  entry.entities.lights = [original];
  const panel = createPanel(entry);
  const open = () => {
    panel.openEditor(0, "lights");
    return [...document.querySelectorAll("ha-dialog form")].at(-1);
  };
  let form = open();
  const mode = value => form.querySelector(`[name="light_mode"][value="${value}"]`).click();
  const hidden = key => form.querySelector(`[data-field="${key}"]`).classList.contains("hidden-field");
  const save = () => panel.formEntity(form, entry.entities.lights[0], "lights");
  expect(hidden("red_command_address")).toBe(true);
  mode("rgbw");
  expect(hidden("white_state_address")).toBe(false);
  expect(() => save()).toThrow();
  for (const [i, channel] of ["red", "green", "blue", "white"].entries()) {
    form.elements[`${channel}_command_address`].value = `DB1,B${i + 2}`;
  }
  form.elements.white_state_address.value = "IB7";
  form.elements.color_scale.value = "100";
  entry.entities.lights[0] = save();
  form = open();
  expect(form.elements.light_mode.value).toBe("rgbw");
  expect(form.elements.color_scale.value).toBe("100");
  expect(form.elements.white_state_address.value).toBe("IB7");
  mode("rgb");
  expect(hidden("white_command_address")).toBe(true);
  expect(save()).not.toHaveProperty("white_state_address");
  mode("dimmable");
  expect(hidden("color_scale")).toBe(true);
  expect(save()).not.toHaveProperty("red_command_address");
  expect(save()).not.toHaveProperty("color_scale");
  mode("on_off");
  expect(save()).not.toHaveProperty("brightness_state_address");
});

test("edits both brightness expressions on one register and hides them for on/off", () => {
  const entry = createEntry();
  const light = {
    uid: "shared", state_address: "DB1,X0.0", brightness_state_address: "DB1,B1",
    red_command_address: "DB1,B2", green_command_address: "DB1,B3",
    blue_command_address: "DB1,B4", white_command_address: "DB1,B5",
  };
  entry.entities.lights = [light];
  const panel = createPanel(entry);
  panel.openEditor(0, "lights");
  const form = document.querySelector("ha-dialog form");
  const row = form.querySelector('[data-value-conversion="brightness"]');
  const mode = value => form.querySelector(`[name="light_mode"][value="${value}"]`).click();
  const save = () => panel.formEntity(form, light, "lights");
  const select = form.elements.vc_brightness_type;
  select.value = "expression";
  select.dispatchEvent(new Event("change", { bubbles: true }));
  expect(row.dataset.direction).toBe("bidirectional_same");
  expect(form.elements.vc_brightness_write_expression.closest("label").hidden).toBe(false);
  form.elements.vc_brightness_read_expression.value = "value * 2.55";
  expect(() => save()).toThrow();
  form.elements.vc_brightness_write_expression.value = "value / 2.55";
  const saved = save();
  expect(saved).not.toHaveProperty("brightness_command_address");
  expect(saved.value_conversions.brightness).toEqual({
    type: "expression", read_expression: "value * 2.55", write_expression: "value / 2.55",
  });
  mode("on_off");
  expect(panel.isConditionalFieldVisible(row, form)).toBe(false);
  expect(save()).not.toHaveProperty("value_conversions");
  mode("dimmable");
  expect(panel.isConditionalFieldVisible(row, form)).toBe(true);
  expect(save().value_conversions).toEqual(saved.value_conversions);
});
