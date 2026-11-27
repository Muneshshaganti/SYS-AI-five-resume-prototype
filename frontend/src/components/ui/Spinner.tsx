

interface SpinnerProps {
  size?: "sm" | "md" | "lg";
}

export default function Spinner({ size = "md" }: SpinnerProps) {
  const dims = { sm: 16, md: 32, lg: 48 };
  const bw = { sm: 2, md: 3, lg: 4 };
  const d = dims[size];
  const b = bw[size];

  return (
    <div
      style={{
        width: `${d}px`,
        height: `${d}px`,
        borderWidth: `${b}px`,
        borderStyle: 'solid',
        borderColor: '#E3E1DA',
        borderTopColor: '#333D79',
        borderRadius: '50%',
        animation: 'spin 0.8s linear infinite',
        boxSizing: 'border-box'
      }}
      role="status"
    />
  );
}
