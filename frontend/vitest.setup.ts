import "@testing-library/jest-dom";

if (typeof window !== "undefined" && typeof window.URL.createObjectURL !== "function") {
  window.URL.createObjectURL = () => "blob:mock";
}
