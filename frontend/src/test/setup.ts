import "@testing-library/jest-dom/vitest";
import { changerLangue } from "../lib/langue";

// Les textes attendus dans ces tests sont en français ; jsdom se présente en anglais.
changerLangue("fr");
