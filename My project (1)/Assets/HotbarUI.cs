using UnityEngine;
using UnityEngine.UI;

public class HotbarUI : MonoBehaviour
{
    public Image[] slots;
    public Color selectedColor = Color.yellow;
    public Color normalColor = Color.white;

    const float SlotSize = 64f;
    const float SlotGap = 8f;
    const float Pad = 10f;
    const float BottomMargin = 24f;
    const float SelectedLift = 10f;

    BlockPlacer blockPlacer;
    RectTransform bar;
    RectTransform[] slotRects;
    Image[] icons;
    Image[] slotHits;
    Outline[] slotOutlines;
    Text[] nameLabels;
    Text[] countLabels;
    InventorySlotView[] slotViews;
    Font font;
    bool built;

    void Awake()
    {
        blockPlacer = FindFirstObjectByType<BlockPlacer>();
        bar = GetComponent<RectTransform>();
        Build();
        Layout();
        UpdateSelection();
        RefreshSlots();
    }

    void Update()
    {
        if (!built) return;
        Layout();
        UpdateSelection();
        RefreshSlots();
        UpdateSlotRaycasts();
    }

    // Панель і слоти збираються тут, в інспекторі нічого чіпати не треба.
    void Build()
    {
        if (bar == null) return;

        for (int c = transform.childCount - 1; c >= 0; c--)
            Destroy(transform.GetChild(c).gameObject);

        Image panel = GetComponent<Image>();
        if (panel == null)
            panel = gameObject.AddComponent<Image>();
        panel.color = new Color(0.06f, 0.06f, 0.07f, 0.92f);
        panel.raycastTarget = false;

        font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
        if (font == null)
            font = Resources.GetBuiltinResource<Font>("Arial.ttf");

        int count = BlockPlacer.SlotCount;
        slots = new Image[count];
        slotRects = new RectTransform[count];
        icons = new Image[count];
        slotHits = new Image[count];
        slotOutlines = new Outline[count];
        nameLabels = new Text[count];
        countLabels = new Text[count];
        slotViews = new InventorySlotView[count];

        float width = BarWidth(count);
        for (int i = 0; i < count; i++)
        {
            GameObject slotGo = NewUi("Slot " + (i + 1), transform);
            RectTransform slotRt = slotGo.GetComponent<RectTransform>();
            slotRt.anchorMin = new Vector2(0.5f, 0.5f);
            slotRt.anchorMax = new Vector2(0.5f, 0.5f);
            slotRt.pivot = new Vector2(0.5f, 0.5f);
            slotRt.sizeDelta = new Vector2(SlotSize, SlotSize);
            float x = -width * 0.5f + Pad + SlotSize * 0.5f + i * (SlotSize + SlotGap);
            slotRt.anchoredPosition = new Vector2(x, 0f);
            slotRects[i] = slotRt;

            Image hit = slotGo.AddComponent<Image>();
            hit.color = new Color(1f, 1f, 1f, 0.01f);
            hit.raycastTarget = false;
            slotHits[i] = hit;

            GameObject frameGo = NewUi("Frame", slotGo.transform);
            Stretch(frameGo.GetComponent<RectTransform>());
            Image frame = frameGo.AddComponent<Image>();
            frame.color = normalColor;
            frame.raycastTarget = false;
            slots[i] = frame;

            Outline edge = frameGo.AddComponent<Outline>();
            edge.effectColor = new Color(0f, 0f, 0f, 0.9f);
            edge.effectDistance = new Vector2(1.5f, -1.5f);
            edge.useGraphicAlpha = true;
            slotOutlines[i] = edge;

            GameObject iconGo = NewUi("Icon", slotGo.transform);
            Stretch(iconGo.GetComponent<RectTransform>());
            Image icon = iconGo.AddComponent<Image>();
            icon.raycastTarget = false;
            icons[i] = icon;

            if (font != null)
            {
                MakeText(slotGo.transform, (i + 1).ToString(), 15, TextAnchor.UpperLeft, true);
                nameLabels[i] = MakeSlotLabel(slotGo.transform, "Name", 12, TextAnchor.LowerCenter, false);
                countLabels[i] = MakeSlotLabel(slotGo.transform, "Count", 13, TextAnchor.LowerRight, true);
            }

            InventorySlotView view = slotGo.AddComponent<InventorySlotView>();
            view.Bind(i, frame, icon, nameLabels[i], countLabels[i]);
            slotViews[i] = view;
        }

        built = true;
    }

    void Layout()
    {
        if (bar == null) return;

        int count = slots != null ? slots.Length : BlockPlacer.SlotCount;
        float width = BarWidth(count);
        float height = Pad * 2f + SlotSize;

        bar.anchorMin = new Vector2(0.5f, 0f);
        bar.anchorMax = new Vector2(0.5f, 0f);
        bar.pivot = new Vector2(0.5f, 0f);
        bar.anchoredPosition = new Vector2(0f, BottomMargin);
        bar.sizeDelta = new Vector2(width, height);
        bar.localRotation = Quaternion.identity;

        float scale = 1f;
        if (Screen.width > 32 && width + 16f > Screen.width)
            scale = (Screen.width - 16f) / width;
        scale = Mathf.Clamp(scale, 0.55f, 1f);
        bar.localScale = new Vector3(scale, scale, 1f);
    }

    void UpdateSelection()
    {
        if (!built || slots == null || blockPlacer == null) return;

        int selected = blockPlacer.GetSelectedBlock();
        for (int i = 0; i < slots.Length; i++)
        {
            bool on = i == selected;

            if (slots[i] != null)
                slots[i].color = on ? selectedColor : normalColor;

            if (slotOutlines[i] != null)
            {
                slotOutlines[i].effectColor = on ? selectedColor : new Color(0f, 0f, 0f, 0.9f);
                slotOutlines[i].effectDistance = on ? new Vector2(3f, -3f) : new Vector2(1.5f, -1.5f);
            }

            if (slotRects[i] != null)
            {
                Vector2 pos = slotRects[i].anchoredPosition;
                pos.y = on ? SelectedLift : 0f;
                slotRects[i].anchoredPosition = pos;
            }

            if (icons[i] != null)
            {
                float inset = on ? 8f : 4f;
                RectTransform iconRt = icons[i].rectTransform;
                iconRt.offsetMin = new Vector2(inset, inset);
                iconRt.offsetMax = new Vector2(-inset, -inset);
            }
        }
    }

    void RefreshSlots()
    {
        if (!built || slotViews == null) return;

        for (int i = 0; i < slotViews.Length; i++)
        {
            if (slotViews[i] != null)
                slotViews[i].Refresh();
        }
    }

    void UpdateSlotRaycasts()
    {
        if (slotHits == null) return;
        bool open = Inventory.IsOpen;
        for (int i = 0; i < slotHits.Length; i++)
        {
            if (slotHits[i] != null)
                slotHits[i].raycastTarget = open;
        }
    }

    float BarWidth(int count)
    {
        if (count < 1) count = 1;
        return Pad * 2f + count * SlotSize + (count - 1) * SlotGap;
    }

    GameObject NewUi(string name, Transform parent)
    {
        GameObject go = new GameObject(name, typeof(RectTransform));
        go.layer = gameObject.layer;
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

    void MakeText(Transform parent, string content, int fontSize, TextAnchor align, bool top)
    {
        GameObject go = NewUi(top ? "Number" : "Name", parent);
        Text text = go.AddComponent<Text>();
        text.font = font;
        text.text = content;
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
        if (top)
        {
            rt.anchorMin = new Vector2(0f, 1f);
            rt.anchorMax = new Vector2(1f, 1f);
            rt.pivot = new Vector2(0f, 1f);
            rt.sizeDelta = new Vector2(-8f, 18f);
            rt.anchoredPosition = new Vector2(5f, -3f);
        }
        else
        {
            rt.anchorMin = new Vector2(0f, 0f);
            rt.anchorMax = new Vector2(1f, 0f);
            rt.pivot = new Vector2(0.5f, 0f);
            rt.sizeDelta = new Vector2(-8f, 16f);
            rt.anchoredPosition = new Vector2(0f, 3f);
        }
    }

    Text MakeSlotLabel(Transform parent, string name, int fontSize, TextAnchor align, bool count)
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
            rt.sizeDelta = new Vector2(-8f, 16f);
            rt.anchoredPosition = new Vector2(-4f, 3f);
        }
        else
        {
            rt.anchorMin = new Vector2(0f, 0.5f);
            rt.anchorMax = new Vector2(1f, 0.5f);
            rt.pivot = new Vector2(0.5f, 0.5f);
            rt.sizeDelta = new Vector2(-8f, 16f);
            rt.anchoredPosition = new Vector2(0f, 0f);
        }
        return text;
    }
}
