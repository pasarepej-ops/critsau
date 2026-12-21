using UnityEngine;
using UnityEngine.UI;

public class InventoryUI : MonoBehaviour
{
    public KeyCode inventoryKey = KeyCode.E;
    public KeyCode closeKey = KeyCode.Escape;

    const float SlotSize = 56f;
    const float SlotGap = 6f;
    const float Pad = 14f;
    const float TitleHeight = 46f;
    const float HotbarGap = 12f;

    Canvas canvas;
    RectTransform overlay;
    RectTransform panel;
    RectTransform cursorGhost;
    Image cursorIcon;
    Text cursorCount;
    Text cursorName;
    Font font;
    InventorySlotView[] mainViews;
    InventorySlotView[] hotbarViews;
    bool built;
    bool open;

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

        GameObject panelGo = NewUi("InventoryPanel", overlay);
        panel = panelGo.GetComponent<RectTransform>();
        panel.anchorMin = new Vector2(0.5f, 0.5f);
        panel.anchorMax = new Vector2(0.5f, 0.5f);
        panel.pivot = new Vector2(0.5f, 0.5f);

        float gridWidth = Inventory.MainCols * SlotSize + (Inventory.MainCols - 1) * SlotGap;
        float gridHeight = Inventory.MainRows * SlotSize + (Inventory.MainRows - 1) * SlotGap;
        float panelWidth = Pad * 2f + gridWidth;
        float panelHeight = Pad * 2f + TitleHeight + gridHeight + HotbarGap + SlotSize;
        panel.sizeDelta = new Vector2(panelWidth, panelHeight);
        panel.anchoredPosition = new Vector2(0f, 36f);

        Image panelImage = panelGo.AddComponent<Image>();
        panelImage.color = new Color(0.12f, 0.12f, 0.13f, 0.96f);
        panelImage.raycastTarget = true;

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
        float gridTop = -Pad - TitleHeight;
        for (int row = 0; row < Inventory.MainRows; row++)
        {
            for (int col = 0; col < Inventory.MainCols; col++)
            {
                int mainIndex = row * Inventory.MainCols + col;
                int slotIndex = Inventory.HotbarSize + mainIndex;
                float x = -gridWidth * 0.5f + SlotSize * 0.5f + col * (SlotSize + SlotGap);
                float y = gridTop - SlotSize * 0.5f - row * (SlotSize + SlotGap);
                mainViews[mainIndex] = CreateSlot(panel, "Main " + (mainIndex + 1), slotIndex, new Vector2(x, y), false);
            }
        }

        hotbarViews = new InventorySlotView[Inventory.HotbarSize];
        float hotbarY = -panelHeight * 0.5f + Pad + SlotSize * 0.5f + 10f;
        for (int i = 0; i < Inventory.HotbarSize; i++)
        {
            float x = -gridWidth * 0.5f + SlotSize * 0.5f + i * (SlotSize + SlotGap);
            hotbarViews[i] = CreateSlot(panel, "InvHotbar " + (i + 1), i, new Vector2(x, hotbarY), true);
        }

        BuildCursorGhost(canvasTf);
        built = true;
    }

    InventorySlotView CreateSlot(Transform parent, string name, int slotIndex, Vector2 pos, bool hotbarRow)
    {
        GameObject slotGo = NewUi(name, parent);
        RectTransform slotRt = slotGo.GetComponent<RectTransform>();
        slotRt.anchorMin = new Vector2(0.5f, 0.5f);
        slotRt.anchorMax = new Vector2(0.5f, 0.5f);
        slotRt.pivot = new Vector2(0.5f, 0.5f);
        slotRt.sizeDelta = new Vector2(SlotSize, SlotSize);
        slotRt.anchoredPosition = pos;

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
        cursorIcon.color = Inventory.PrefabColor(inventory.HeldPrefab);
        if (cursorName != null)
            cursorName.text = Inventory.PrefabLabel(inventory.HeldPrefab);
        if (cursorCount != null)
            cursorCount.text = inventory.HeldCount.ToString();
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
