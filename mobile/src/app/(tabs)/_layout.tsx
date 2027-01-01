import MaterialCommunityIcons from "@expo/vector-icons/MaterialCommunityIcons";
import { Tabs } from "expo-router";
import type { ComponentProps } from "react";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { color, font } from "@/ui/theme";

type IconName = ComponentProps<typeof MaterialCommunityIcons>["name"];

const icon = (name: IconName) =>
  function TabIcon({ focused }: { focused: boolean }) {
    const tint = focused ? color.papaya : color.steel70;
    return <MaterialCommunityIcons name={name} size={24} color={tint} />;
  };

export default function TabLayout() {
  const { bottom } = useSafeAreaInsets();
  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: color.papaya,
        tabBarInactiveTintColor: color.steel70,
        // Saira is taller than the system font, so the bar needs more than its default height.
        tabBarStyle: {
          height: 72 + bottom,
          paddingTop: 6,
          paddingBottom: 8 + bottom,
          backgroundColor: color.panel,
          borderTopColor: color.line,
        },
        tabBarLabelStyle: { fontFamily: font.strong, fontSize: 12, lineHeight: 18 },
        tabBarAllowFontScaling: false, // four labels already fill the bar
        sceneStyle: { backgroundColor: color.carbon },
      }}
    >
      {/* The spoken labels stop Android reading the icon font's own characters aloud. */}
      <Tabs.Screen name="index" options={{ title: "Live", tabBarAccessibilityLabel: "Live", tabBarIcon: icon("access-point") }} />
      <Tabs.Screen name="score" options={{ title: "Score", tabBarAccessibilityLabel: "Score", tabBarIcon: icon("plus-box") }} />
      <Tabs.Screen
        name="matches"
        options={{ title: "My matches", tabBarAccessibilityLabel: "My matches", tabBarIcon: icon("format-list-bulleted") }}
      />
      <Tabs.Screen name="account" options={{ title: "Account", tabBarAccessibilityLabel: "Account", tabBarIcon: icon("account") }} />
    </Tabs>
  );
}
