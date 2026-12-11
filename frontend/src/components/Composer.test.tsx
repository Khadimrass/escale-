import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Composer } from "./Composer";

describe("Composer", () => {
  it("sends on Enter and keeps Shift+Enter for new lines", async () => {
    const onSend = vi.fn();
    render(<Composer onSend={onSend} />);
    const box = screen.getByLabelText("Ta question");
    await userEvent.type(box, "Escale à Doha ?{Shift>}{Enter}{/Shift}merci{Enter}");
    expect(onSend).toHaveBeenCalledWith("Escale à Doha ?\nmerci");
    expect(box).toHaveValue("");
  });

  it("shows a stop button while answering", async () => {
    const onStop = vi.fn();
    render(<Composer onSend={() => {}} onStop={onStop} busy />);
    await userEvent.click(screen.getByRole("button", { name: "Arrêter la réponse" }));
    expect(onStop).toHaveBeenCalled();
  });
});
