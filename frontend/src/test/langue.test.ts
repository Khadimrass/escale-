import { changerLangue, deviner, t } from "../lib/langue";

describe("la langue", () => {
  it("suit l'adresse, puis le choix gardé, puis le navigateur", () => {
    expect(deviner("?lang=en", "fr", "fr-FR")).toBe("en");
    expect(deviner("", "fr", "en-US")).toBe("fr");
    expect(deviner("", null, "fr-SN")).toBe("fr");
    expect(deviner("", null, "tr-TR")).toBe("en");
    expect(deviner("?lang=xx", "autre", "de")).toBe("en");
  });
  it("change le texte, l'attribut de la page et le choix gardé", () => {
    changerLangue("en");
    expect(t("oui", "yes")).toBe("yes");
    expect(document.documentElement.lang).toBe("en");
    expect(localStorage.getItem("langue")).toBe("en");
    changerLangue("fr");
    expect(t("oui", "yes")).toBe("oui");
  });
});
