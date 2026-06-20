import { Stack } from "expo-router";

export default function RootLayout() {
  return (
    <Stack
      screenOptions={{
        headerStyle: { backgroundColor: "#101820" },
        headerTintColor: "#ffffff",
        contentStyle: { backgroundColor: "#f5f7f9" }
      }}
    />
  );
}
