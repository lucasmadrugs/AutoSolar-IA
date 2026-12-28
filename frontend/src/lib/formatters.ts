export function formatCurrencyBRL(value: number): string {
  return new Intl.NumberFormat("pt-BR", {
    style: "currency",
    currency: "BRL",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(Number.isFinite(value) ? value : 0);
}

export function formatNumberBR(value: number, decimals = 1): string {
  return new Intl.NumberFormat("pt-BR", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(Number.isFinite(value) ? value : 0);
}

// A terceira casa de kWp distingue potências que diferem por um watt.
const powerBR = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 3 });
export function formatKwpBR(value: number): string {
  return powerBR.format(value);
}

export function formatDateBR(isoString: string): string {
  // DATE não representa um instante em UTC. Preserve o dia em qualquer fuso.
  if (/^\d{4}-\d{2}-\d{2}$/.test(isoString)) return isoString.split("-").reverse().join("/");
  try {
    return new Intl.DateTimeFormat("pt-BR", {
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
    }).format(new Date(isoString));
  } catch {
    return isoString;
  }
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function maskCNPJ(raw: string): string {
  const digits = raw.replace(/\D/g, "").slice(0, 14);
  return digits
    .replace(/^(\d{2})(\d)/, "$1.$2")
    .replace(/^(\d{2})\.(\d{3})(\d)/, "$1.$2.$3")
    .replace(/\.(\d{3})(\d)/, ".$1/$2")
    .replace(/(\d{4})(\d)/, "$1-$2");
}

export function maskCpfOrCnpj(raw: string): string {
  const digits = raw.replace(/\D/g, "").slice(0, 14);
  if (digits.length <= 11) {
    return digits
      .replace(/^(\d{3})(\d)/, "$1.$2")
      .replace(/^(\d{3})\.(\d{3})(\d)/, "$1.$2.$3")
      .replace(/\.(\d{3})(\d)/, ".$1-$2");
  }
  return maskCNPJ(digits);
}

export function maskPhoneBR(raw: string): string {
  const digits = raw.replace(/\D/g, "").slice(0, 11);
  if (digits.length <= 10) {
    return digits
      .replace(/^(\d{2})(\d)/, "($1) $2")
      .replace(/(\d{4})(\d)/, "$1-$2");
  }
  return digits
    .replace(/^(\d{2})(\d)/, "($1) $2")
    .replace(/(\d{5})(\d)/, "$1-$2");
}

export function buildDefault12Months(defaultKwh = 520): Array<{ month: string; kwh: number }> {
  const labels = ["JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ"];
  const now = new Date();
  const curMonth = now.getMonth() + 1;
  const curYear = now.getFullYear();
  const result: Array<{ month: string; kwh: number }> = [];

  for (let offset = 12; offset >= 1; offset--) {
    let m = curMonth - offset;
    let y = curYear;
    while (m <= 0) {
      m += 12;
      y -= 1;
    }
    result.push({
      month: `${labels[m - 1]}/${String(y).slice(-2)}`,
      kwh: defaultKwh,
    });
  }
  return result;
}

export function validateCpfCnpjInline(raw: string): string | null {
  const digits = raw.replace(/\D/g, "");
  if (!digits) return null; // Falta não gera warning inline; só erro de formato
  if (digits.length !== 11 && digits.length !== 14) {
    return "CPF deve ter 11 dígitos ou CNPJ deve ter 14 dígitos.";
  }
  if (/^(\d)\1+$/.test(digits)) {
    return "CPF/CNPJ com todos os dígitos repetidos é inválido.";
  }
  if (digits.length === 11) {
    let sum = 0;
    for (let i = 0; i < 9; i++) sum += Number(digits[i]) * (10 - i);
    let d1 = (sum * 10) % 11;
    if (d1 === 10) d1 = 0;
    if (d1 !== Number(digits[9])) return "Dígito verificador de CPF inválido.";
    sum = 0;
    for (let i = 0; i < 10; i++) sum += Number(digits[i]) * (11 - i);
    let d2 = (sum * 10) % 11;
    if (d2 === 10) d2 = 0;
    if (d2 !== Number(digits[10])) return "Dígito verificador de CPF inválido.";
  } else {
    const w1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2];
    const w2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2];
    let sum = 0;
    for (let i = 0; i < 12; i++) sum += Number(digits[i]) * w1[i];
    const d1 = sum % 11 < 2 ? 0 : 11 - (sum % 11);
    if (d1 !== Number(digits[12])) return "Dígito verificador de CNPJ inválido.";
    sum = 0;
    for (let i = 0; i < 13; i++) sum += Number(digits[i]) * w2[i];
    const d2 = sum % 11 < 2 ? 0 : 11 - (sum % 11);
    if (d2 !== Number(digits[13])) return "Dígito verificador de CNPJ inválido.";
  }
  return null;
}
