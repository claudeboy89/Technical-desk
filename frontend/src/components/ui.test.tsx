import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { Badge, Button, Card, EmptyState, ErrorBanner } from "./ui";

describe("Badge", () => {
  it("renders the value with underscores turned into spaces", () => {
    render(<Badge value="closed_with_exposure" />);
    expect(screen.getByText("closed with exposure")).toBeInTheDocument();
  });

  it("renders an unknown status without crashing", () => {
    render(<Badge value="some_unmapped_status" />);
    expect(screen.getByText("some unmapped status")).toBeInTheDocument();
  });
});

describe("Button", () => {
  it("calls onClick when clicked", async () => {
    const onClick = vi.fn();
    render(<Button onClick={onClick}>Guardar</Button>);
    await userEvent.click(screen.getByText("Guardar"));
    expect(onClick).toHaveBeenCalledTimes(1);
  });

  it("does not call onClick when disabled", async () => {
    const onClick = vi.fn();
    render(
      <Button onClick={onClick} disabled>
        Guardar
      </Button>,
    );
    await userEvent.click(screen.getByText("Guardar"));
    expect(onClick).not.toHaveBeenCalled();
  });
});

describe("ErrorBanner", () => {
  it("renders nothing when message is null", () => {
    const { container } = render(<ErrorBanner message={null} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("renders the message when present", () => {
    render(<ErrorBanner message="algo salió mal" />);
    expect(screen.getByText("algo salió mal")).toBeInTheDocument();
  });
});

describe("EmptyState", () => {
  it("renders its children", () => {
    render(<EmptyState>No hay datos</EmptyState>);
    expect(screen.getByText("No hay datos")).toBeInTheDocument();
  });
});

describe("Card", () => {
  it("renders a title and children", () => {
    render(<Card title="Resumen">contenido</Card>);
    expect(screen.getByText("Resumen")).toBeInTheDocument();
    expect(screen.getByText("contenido")).toBeInTheDocument();
  });
});
