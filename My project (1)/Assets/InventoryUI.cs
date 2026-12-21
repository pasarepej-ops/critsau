using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

public class InventoryUI : MonoBehaviour
{
    public KeyCode inventoryKey = KeyCode.E;
    public KeyCode closeKey = KeyCode.Escape;

    const float SlotSize = 56f;
    const float SlotGap = 6f;
    const float Pad = 14f;
    const float TitleHeight = 46f;
    const float HotbarGap = 16f;
    const float SeparatorHeight = 2f;
    const float ScreenEdge = 8f;
    const float HudBottomMargin = 24f;
    const float HudPad = 10f;
    const float HudSlotSize = 64f;
    const float HudSelectedLift = 10f;

    Canvas canvas;
    RectTransform overlay;
    RectTransform panel;
    RectTransform separator;
    RectTransform cursorGhost;
    Image cursorIcon;
    Text cursorCount;
    Text cursorName;
    Font font;
    InventorySlotView[] mainViews;
    InventorySlotView[] hotbarViews;
    bool built;
    bool open;
    int lastScreenWidth;
    int lastScreenHeight;

    void Awake()
    {
        canvas = GetComponent<Canvas>();
        if (canvas == null)
            canvas = FindFirstObjectByType<Canvas>();
        Build();
        SetOpen(false);
    }

    void Update()
    {
        if (!built) return;

        if (Input.GetKeyDown(inventoryKey))
            SetOpen(!open);
        else if (open && Input.GetKeyDown(closeKey))
            SetOpen(false);

        if (open)
        {
            if (Screen.width != lastScreenWidth || Screen.height != lastScreenHeight)
                LayoutPanel();
            RefreshViews();
            UpdateCursorGhost();
        }
    }

    void LateUpdate()
    {
        if (open)
            UpdateCursorGhost();
    }

    // Панель збирається тут, в інспекторі нічого чіпати не треба.
    void Build()
    {
        if (canvas == null) return;

        font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
        if (font == null)
            font = Resources.GetBuiltinResource<Font>("Arial.ttf");

        Transform canvasTf = canvas.transform;

        GameObject overlayGo = NewUi("InventoryOverlay", canvasTf);
        overlay = overlayGo.GetComponent<RectTransform>();
        Stretch(overlay);
        Image dim = overlayGo.AddComponent<Image>();
        dim.color = new Color(0f, 0f, 0f, 0.45f);
        dim.raycastTarget = true;
        overlayGo.AddComponent<InventoryBackgroundClick>();

        GameObject panelGo = NewUi("InventoryPanel", overlay);
        panel = panelGo.GetComponent<RectTransform>();
        panel.anchorMin = new Vector2(0.5f, 0.5f);
        panel.anchorMax = new Vector2(0.5f, 0.5f);
        panel.pivot = new Vector2(0.5f, 0.5f);

        Image panelImage = panelGo.AddComponent<Image>();
        panelImage.color = new Color(0.12f, 0.12f, 0.13f, 0.96f);
        panelImage.raycastTarget = true;
        panelGo.AddComponent<InventoryBackgroundClick>();

        Outline panelEdge = panelGo.AddComponent<Outline>();
        panelEdge.effectColor = new Color(0f, 0f, 0f, 0.9f);
        panelEdge.effectDistance = new Vector2(2f, -2f);

        if (font != null)
        {
            MakeLabel(panel, "Inventory", 20, TextAnchor.MiddleCenter,
                new Vector2(0f, 1f), new Vector2(1f, 1f), new Vector2(0.5f, 1f),
                new Vector2(0f, -6f), new Vector2(-16f, 22f));
            MakeLabel(panel, "LMB pick/place   RMB split/one   E / Esc close", 12, TextAnchor.MiddleCenter,
                new Vector2(0f, 1f), new Vector2(1f, 1f), new Vector2(0.5f, 1f),
                new Vector2(0f, -26f), new Vector2(-12f, 16f));
        }

        mainViews = new InventorySlotView[Inventory.MainSize];
        for (int row = 0; row < Inventory.MainRows; row++)
        {
            for (int col = 0; col < Inventory.MainCols; col++)
            {
                int mainIndex = row * Inventory.MainCols + col;
                int slotIndex = Inventory.HotbarSize + mainIndex;
                mainViews[mainIndex] = CreateSlot(panel, "Main " + (mainIndex + 1), slotIndex, false);
            }
        }

        GameObject separatorGo = NewUi("HotbarSeparator", panel);
        separator = separatorGo.GetComponent<RectTransform>();
        separator.anchorMin = new Vector2(0.5f, 0.5f);
        separator.anchorMax = new Vector2(0.5f, 0.5f);
        separator.pivot = new Vector2(0.5f, 0.5f);
        Image separatorImage = separatorGo.AddComponent<Image>();
        separatorImage.color = new Color(1f, 1f, 1f, 0.12f);
        separatorImage.raycastTarget = false;

        hotbarViews = new InventorySlotView[Inventory.HotbarSize];
        for (int i = 0; i < Inventory.HotbarSize; i++)
            hotbarViews[i] = CreateSlot(panel, "InvHotbar " + (i + 1), i, true);

        BuildCursorGhost(canvasTf);
        LayoutPanel();
        built = true;
    }

    void LayoutPanel()
    {
        if (panel == null) return;

        lastScreenWidth = Screen.width;
        lastScreenHeight = Screen.height;

        float gridWidth = GridWidth();
        float gridHeight = GridHeight();
        float panelWidth = Pad * 2f + gridWidth;
        float panelHeight = PanelHeight(gridHeight);

        panel.anchorMin = new Vector2(0.5f, 0.5f);
        panel.anchorMax = new Vector2(0.5f, 0.5f);
        panel.pivot = new Vector2(0.5f, 0.5f);
        panel.sizeDelta = new Vector2(panelWidth, panelHeight);
        panel.localRotation = Quaternion.identity;

        float hudReserve = HudReserve();
        float availableHeight = Mathf.Max(32f, Screen.height - hudReserve - ScreenEdge * 2f);
        float availableWidth = Mathf.Max(32f, Screen.width - ScreenEdge * 2f);
        float scale = 1f;
        if (panelHeight > availableHeight)
            scale = availableHeight / panelHeight;
        if (panelWidth > availableWidth)
            scale = Mathf.Min(scale, availableWidth / panelWidth);
        scale = Mathf.Clamp(scale, 0.4f, 1f);
        panel.localScale = new Vector3(scale, scale, 1f);

        float scaledHeight = panelHeight * scale;
        float halfScreen = Screen.height * 0.5f;
        float minCenterY = -halfScreen + hudReserve + scaledHeight * 0.5f + ScreenEdge;
        float maxCenterY = halfScreen - scaledHeight * 0.5f - ScreenEdge;
        float preferredY = 20f;
        float y = preferredY;
        if (minCenterY > maxCenterY)
            y = (minCenterY + maxCenterY) * 0.5f;
        else
            y = Mathf.Clamp(preferredY, minCenterY, maxCenterY);
        panel.anchoredPosition = new Vector2(0f, y);

        LayoutSlots(gridWidth, panelHeight);
    }

    void LayoutSlots(float gridWidth, float panelHeight)
    {
        float top = panelHeight * 0.5f;
        float firstRowCenterY = top - Pad - TitleHeight - SlotSize * 0.5f;

        if (mainViews != null)
        {
            for (int row = 0; row < Inventory.MainRows; row++)
            {
                for (int col = 0; col < Inventory.MainCols; col++)
                {
                    int mainIndex = row * Inventory.MainCols + col;
                    if (mainViews[mainIndex] == null) continue;
                    RectTransform slotRt = mainViews[mainIndex].GetComponent<RectTransform>();
                    float x = -gridWidth * 0.5f + SlotSize * 0.5f + col * (SlotSize + SlotGap);
                    float y = firstRowCenterY - row * (SlotSize + SlotGap);
                    PlaceSlot(slotRt, new Vector2(x, y));
                }
            }
        }

        float gridBottom = firstRowCenterY - (Inventory.MainRows - 1) * (SlotSize + SlotGap) - SlotSize * 0.5f;
        float hotbarCenterY = -panelHeight * 0.5f + Pad + SlotSize * 0.5f;
        float separatorY = (gridBottom + (hotbarCenterY + SlotSize * 0.5f)) * 0.5f;

        if (separator != null)
        {
            separator.anchorMin = new Vector2(0.5f, 0.5f);
            separator.anchorMax = new Vector2(0.5f, 0.5f);
            separator.pivot = new Vector2(0.5f, 0.5f);
            separator.sizeDelta = new Vector2(gridWidth, SeparatorHeight);
            separator.anchoredPosition = new Vector2(0f, separatorY);
        }

        if (hotbarViews != null)
        {
            for (int i = 0; i < hotbarViews.Length; i++)
            {
                if (hotbarViews[i] == null) continue;
                RectTransform slotRt = hotbarViews[i].GetComponent<RectTransform>();
                float x = -gridWidth * 0.5f + SlotSize * 0.5f + i * (SlotSize + SlotGap);
                PlaceSlot(slotRt, new Vector2(x, hotbarCenterY));
            }
        }
    }

    static void PlaceSlot(RectTransform slotRt, Vector2 pos)
    {
        if (slotRt == null) return;
        slotRt.anchorMin = new Vector2(0.5f, 0.5f);
        slotRt.anchorMax = new Vector2(0.5f, 0.5f);
        slotRt.pivot = new Vector2(0.5f, 0.5f);
        slotRt.sizeDelta = new Vector2(SlotSize, SlotSize);
        slotRt.anchoredPosition = pos;
        slotRt.localScale = Vector3.one;
        slotRt.localRotation = Quaternion.identity;
    }

    static float GridWidth()
    {
        return Inventory.MainCols * SlotSize + (Inventory.MainCols - 1) * SlotGap;
    }

    static float GridHeight()
    {
        return Inventory.MainRows * SlotSize + (Inventory.MainRows - 1) * SlotGap;
    }

    static float PanelHeight(float gridHeight)
    {
        return Pad + TitleHeight + gridHeight + HotbarGap + SlotSize + Pad;
    }

    static float HudReserve()
    {
        return HudBottomMargin + HudPad * 2f + HudSlotSize + HudSelectedLift;
    }

    InventorySlotView CreateSlot(Transform parent, string name, int slotIndex, bool hotbarRow)
    {
        GameObject slotGo = NewUi(name, parent);
        RectTransform slotRt = slotGo.GetComponent<RectTransform>();
        slotRt.anchorMin = new Vector2(0.5f, 0.5f);
        slotRt.anchorMax = new Vector2(0.5f, 0.5f);
        slotRt.pivot = new Vector2(0.5f, 0.5f);
        slotRt.sizeDelta = new Vector2(SlotSize, SlotSize);

        Image hit = slotGo.AddComponent<Image>();
        hit.color = new Color(1f, 1f, 1f, 0.01f);
        hit.raycastTarget = true;

        GameObject frameGo = NewUi("Frame", slotGo.transform);
        Stretch(frameGo.GetComponent<RectTransform>());
        Image frame = frameGo.AddComponent<Image>();
        frame.color = hotbarRow ? new Color(0.85f, 0.85f, 0.82f, 1f) : Color.white;
        frame.raycastTarget = false;

        Outline edge = frameGo.AddComponent<Outline>();
        edge.effectColor = new Color(0f, 0f, 0f, 0.9f);
        edge.effectDistance = new Vector2(1.5f, -1.5f);

        GameObject iconGo = NewUi("Icon", slotGo.transform);
        Stretch(iconGo.GetComponent<RectTransform>());
        Image icon = iconGo.AddComponent<Image>();
        icon.raycastTarget = false;
        RectTransform iconRt = icon.rectTransform;
        iconRt.offsetMin = new Vector2(4f, 4f);
        iconRt.offsetMax = new Vector2(-4f, -4f);

        Text nameText = null;
        Text countText = null;
        if (font != null)
        {
            nameText = MakeSlotText(slotGo.transform, "Name", 11, TextAnchor.LowerCenter, false);
            countText = MakeSlotText(slotGo.transform, "Count", 13, TextAnchor.LowerRight, true);
        }

        InventorySlotView view = slotGo.AddComponent<InventorySlotView>();
        view.Bind(slotIndex, frame, icon, nameText, countText);
        return view;
    }

    void BuildCursorGhost(Transform canvasTf)
    {
        GameObject ghostGo = NewUi("CursorStack", canvasTf);
        cursorGhost = ghostGo.GetComponent<RectTransform>();
        cursorGhost.anchorMin = new Vector2(0f, 0f);
        cursorGhost.anchorMax = new Vector2(0f, 0f);
        cursorGhost.pivot = new Vector2(0.5f, 0.5f);
        cursorGhost.sizeDelta = new Vector2(SlotSize, SlotSize);

        CanvasGroup ghostGroup = ghostGo.AddComponent<CanvasGroup>();
        ghostGroup.blocksRaycasts = false;
        ghostGroup.interactable = false;

        cursorIcon = ghostGo.AddComponent<Image>();
        cursorIcon.raycastTarget = false;

        if (font != null)
        {
            cursorName = MakeSlotText(ghostGo.transform, "Name", 11, TextAnchor.LowerCenter, false);
            cursorCount = MakeSlotText(ghostGo.transform, "Count", 13, TextAnchor.LowerRight, true);
        }

        ghostGo.SetActive(false);
    }

    void SetOpen(bool value)
    {
        open = value;
        Inventory.SetOpen(open);

        if (overlay != null)
            overlay.gameObject.SetActive(open);
        if (cursorGhost != null && !open)
            cursorGhost.gameObject.SetActive(false);

        RaiseHotbarAboveOverlay();

        if (open)
        {
            Cursor.lockState = CursorLockMode.None;
            Cursor.visible = true;
            LayoutPanel();
            RefreshViews();
            UpdateCursorGhost();
        }
        else
        {
            if (Inventory.Instance != null)
                Inventory.Instance.ReturnHeldToInventory();
            InventorySlotView.RefreshAll();
            Cursor.lockState = CursorLockMode.Locked;
            Cursor.visible = false;
        }
    }

    void RaiseHotbarAboveOverlay()
    {
        HotbarUI hotbar = FindFirstObjectByType<HotbarUI>();
        if (hotbar == null) return;

        if (open)
        {
            if (overlay != null)
                overlay.SetAsLastSibling();
            hotbar.transform.SetAsLastSibling();
            if (cursorGhost != null)
                cursorGhost.SetAsLastSibling();
        }
    }

    void RefreshViews()
    {
        if (mainViews != null)
        {
            for (int i = 0; i < mainViews.Length; i++)
            {
                if (mainViews[i] != null)
                    mainViews[i].Refresh();
            }
        }

        if (hotbarViews != null)
        {
            for (int i = 0; i < hotbarViews.Length; i++)
            {
                if (hotbarViews[i] != null)
                    hotbarViews[i].Refresh();
            }
        }

        InventorySlotView.RefreshAll();
    }

    void UpdateCursorGhost()
    {
        if (cursorGhost == null) return;

        Inventory inventory = Inventory.Instance;
        bool show = open && inventory != null && inventory.HasHeld;
        cursorGhost.gameObject.SetActive(show);
        if (!show) return;

        cursorGhost.SetAsLastSibling();
        cursorGhost.position = Input.mousePosition;
        cursorIcon.raycastTarget = false;
        cursorIcon.color = Inventory.PrefabColor(inventory.HeldPrefab);
        if (cursorName != null)
        {
            cursorName.raycastTarget = false;
            cursorName.text = Inventory.PrefabLabel(inventory.HeldPrefab);
        }
        if (cursorCount != null)
        {
            cursorCount.raycastTarget = false;
            cursorCount.text = inventory.HeldCount.ToString();
        }
    }

    GameObject NewUi(string name, Transform parent)
    {
        GameObject go = new GameObject(name, typeof(RectTransform));
        go.layer = canvas != null ? canvas.gameObject.layer : 5;
        go.transform.SetParent(parent, false);
        return go;
    }

    void Stretch(RectTransform rt)
    {
        rt.anchorMin = Vector2.zero;
        rt.anchorMax = Vector2.one;
        rt.offsetMin = Vector2.zero;
        rt.offsetMax = Vector2.zero;
        rt.pivot = new Vector2(0.5f, 0.5f);
    }

    Text MakeSlotText(Transform parent, string name, int fontSize, TextAnchor align, bool count)
    {
        GameObject go = NewUi(name, parent);
        Text text = go.AddComponent<Text>();
        text.font = font;
        text.text = "";
        text.fontSize = fontSize;
        text.fontStyle = FontStyle.Bold;
        text.alignment = align;
        text.color = Color.white;
        text.raycastTarget = false;
        text.supportRichText = false;
        text.horizontalOverflow = HorizontalWrapMode.Overflow;
        text.verticalOverflow = VerticalWrapMode.Overflow;

        Outline shadow = go.AddComponent<Outline>();
        shadow.effectColor = new Color(0f, 0f, 0f, 0.95f);
        shadow.effectDistance = new Vector2(1f, -1f);

        RectTransform rt = text.rectTransform;
        if (count)
        {
            rt.anchorMin = new Vector2(0f, 0f);
            rt.anchorMax = new Vector2(1f, 0f);
            rt.pivot = new Vector2(1f, 0f);
            rt.sizeDelta = new Vector2(-6f, 16f);
            rt.anchoredPosition = new Vector2(-3f, 2f);
        }
        else
        {
            rt.anchorMin = new Vector2(0f, 0.5f);
            rt.anchorMax = new Vector2(1f, 0.5f);
            rt.pivot = new Vector2(0.5f, 0.5f);
            rt.sizeDelta = new Vector2(-6f, 16f);
            rt.anchoredPosition = new Vector2(0f, 2f);
        }
        return text;
    }

    void MakeLabel(Transform parent, string content, int fontSize, TextAnchor align,
        Vector2 anchorMin, Vector2 anchorMax, Vector2 pivot, Vector2 pos, Vector2 size)
    {
        GameObject go = NewUi("Label", parent);
        Text text = go.AddComponent<Text>();
        text.font = font;
        text.text = content;
        text.fontSize = fontSize;
        text.fontStyle = FontStyle.Bold;
        text.alignment = align;
        text.color = Color.white;
        text.raycastTarget = false;

        Outline shadow = go.AddComponent<Outline>();
        shadow.effectColor = new Color(0f, 0f, 0f, 0.95f);
        shadow.effectDistance = new Vector2(1f, -1f);

        RectTransform rt = text.rectTransform;
        rt.anchorMin = anchorMin;
        rt.anchorMax = anchorMax;
        rt.pivot = pivot;
        rt.anchoredPosition = pos;
        rt.sizeDelta = size;
    }
}

// Clicks on the dim overlay or panel gaps must never drop or clear a held stack.
public class InventoryBackgroundClick : MonoBehaviour, IPointerClickHandler
{
    public void OnPointerClick(PointerEventData eventData)
    {
        if (!Inventory.IsOpen || Inventory.Instance == null) return;
        if (eventData.button != PointerEventData.InputButton.Left
            && eventData.button != PointerEventData.InputButton.Right)
            return;

        if (OriginatedOnSlot(eventData))
            return;

        Inventory.Instance.HandleBackgroundClick();
    }

    static bool OriginatedOnSlot(PointerEventData eventData)
    {
        if (HasSlot(eventData.pointerPress)) return true;
        if (HasSlot(eventData.pointerEnter)) return true;
        if (eventData.pointerCurrentRaycast.gameObject != null
            && HasSlot(eventData.pointerCurrentRaycast.gameObject))
            return true;
        return false;
    }

    static bool HasSlot(GameObject go)
    {
        return go != null && go.GetComponentInParent<InventorySlotView>() != null;
    }
}
