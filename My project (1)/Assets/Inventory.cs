using UnityEngine;

[DefaultExecutionOrder(-50)]
public class Inventory : MonoBehaviour
{
    public const int HotbarSize = 9;
    public const int MainRows = 3;
    public const int MainCols = 9;
    public const int MainSize = MainRows * MainCols;
    public const int TotalSlots = HotbarSize + MainSize;
    public const int ArmorSize = 4;
    public const int CraftingSize = 4;
    public const int ArmorStart = TotalSlots;
    public const int CraftingStart = ArmorStart + ArmorSize;
    public const int OutputSlot = CraftingStart + CraftingSize;
    public const int AllSlots = OutputSlot + 1;

    public static Inventory Instance { get; private set; }
    public static bool IsOpen { get; private set; }

    public int maxStackSize = 64;

    GameObject[] prefabs;
    int[] counts;
    GameObject heldPrefab;
    int heldCount;
    int heldFromSlot = -1;
    bool starterFilled;

    public GameObject HeldPrefab { get { return heldPrefab; } }
    public int HeldCount { get { return heldCount; } }
    public bool HasHeld { get { return heldPrefab != null && heldCount > 0; } }

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    static void Bootstrap()
    {
        if (FindFirstObjectByType<Inventory>() == null)
        {
            PlayerMovement player = FindFirstObjectByType<PlayerMovement>();
            if (player != null)
                player.gameObject.AddComponent<Inventory>();
            else
                new GameObject("Inventory").AddComponent<Inventory>();
        }

        if (FindFirstObjectByType<InventoryUI>() == null)
        {
            Canvas canvas = FindFirstObjectByType<Canvas>();
            if (canvas != null)
                canvas.gameObject.AddComponent<InventoryUI>();
        }
    }

    void Awake()
    {
        if (Instance != null && Instance != this)
        {
            Destroy(this);
            return;
        }

        Instance = this;
        IsOpen = false;
        prefabs = new GameObject[AllSlots];
        counts = new int[AllSlots];
        FillStarterStacks();
    }

    void Start()
    {
        FillStarterStacks();
    }

    void OnDestroy()
    {
        if (Instance == this)
        {
            Instance = null;
            IsOpen = false;
        }
    }

    public static void SetOpen(bool open)
    {
        IsOpen = open;
    }

    public GameObject GetPrefab(int slot)
    {
        if (!ValidSlot(slot) || counts[slot] <= 0) return null;
        return prefabs[slot];
    }

    public int GetCount(int slot)
    {
        if (!ValidSlot(slot)) return 0;
        return counts[slot];
    }

    public GameObject GetHotbarPrefab(int hotbarIndex)
    {
        return GetPrefab(hotbarIndex);
    }

    public int GetHotbarCount(int hotbarIndex)
    {
        return GetCount(hotbarIndex);
    }

    public bool ConsumeHotbar(int hotbarIndex, int amount)
    {
        if (hotbarIndex < 0 || hotbarIndex >= HotbarSize) return false;
        if (amount <= 0 || counts[hotbarIndex] < amount || prefabs[hotbarIndex] == null) return false;

        counts[hotbarIndex] -= amount;
        if (counts[hotbarIndex] <= 0)
            ClearSlot(hotbarIndex);
        return true;
    }

    // Спочатку докладаємо в існуючі стаки, потім у порожні слоти (хотбар, далі сітка).
    public int TryAdd(GameObject prefab, int amount)
    {
        if (prefab == null || amount <= 0) return amount;
        EnsureArrays();

        int left = amount;
        left = MergeIntoExisting(prefab, left);
        left = FillEmptySlots(prefab, left);
        return left;
    }

    public bool CanAdd(GameObject prefab, int amount)
    {
        if (prefab == null || amount <= 0) return true;
        EnsureArrays();

        int left = amount;
        int max = MaxStack;
        for (int i = 0; i < TotalSlots && left > 0; i++)
        {
            if (prefabs[i] == prefab && counts[i] > 0 && counts[i] < max)
                left -= Mathf.Min(max - counts[i], left);
        }
        for (int i = 0; i < TotalSlots && left > 0; i++)
        {
            if (prefabs[i] == null || counts[i] <= 0)
                left -= Mathf.Min(max, left);
        }
        return left <= 0;
    }

    public void HandleSlotClick(int slot, bool rightClick)
    {
        if (!ValidSlot(slot)) return;
        // Output stays a stub until recipes exist: never pick up or place here.
        if (slot == OutputSlot) return;

        if (rightClick)
            RightClick(slot);
        else
            LeftClick(slot);
    }

    // Gap / overlay / outside-slot clicks keep the held stack on the cursor.
    public void HandleBackgroundClick()
    {
    }

    public void ReturnHeldToInventory()
    {
        if (!HasHeld) return;

        if (TryPlaceHeldInSlot(heldFromSlot))
            return;

        int left = TryAdd(heldPrefab, heldCount);
        if (left <= 0)
        {
            ClearHeld();
            return;
        }

        heldCount = left;
        if (TryPlaceHeldInSlot(heldFromSlot))
            return;

        DropHeldInWorld();
        ClearHeld();
    }

    // Crafting (and the unused output stub) never keep items after the window closes.
    public void ReturnCraftingToInventory()
    {
        EnsureArrays();
        for (int i = 0; i < CraftingSize; i++)
            ReturnSlotToInventory(CraftingStart + i);
        ReturnSlotToInventory(OutputSlot);
    }

    public static bool IsArmorSlot(int slot)
    {
        return slot >= ArmorStart && slot < ArmorStart + ArmorSize;
    }

    public static bool IsCraftingSlot(int slot)
    {
        return slot >= CraftingStart && slot < CraftingStart + CraftingSize;
    }

    public static bool IsOutputSlot(int slot)
    {
        return slot == OutputSlot;
    }

    public GameObject FindPrefabForBlock(GameObject instance)
    {
        if (instance == null) return null;

        BlockPlacer placer = FindFirstObjectByType<BlockPlacer>();
        if (placer == null || placer.blockPrefabs == null) return null;

        string instanceName = CleanName(instance.name);
        Renderer instanceRenderer = instance.GetComponent<Renderer>();
        Material instanceMat = instanceRenderer != null ? instanceRenderer.sharedMaterial : null;

        for (int i = 0; i < placer.blockPrefabs.Length; i++)
        {
            GameObject prefab = placer.blockPrefabs[i];
            if (prefab == null) continue;
            if (CleanName(prefab.name) == instanceName)
                return prefab;
        }

        if (instanceMat != null)
        {
            for (int i = 0; i < placer.blockPrefabs.Length; i++)
            {
                GameObject prefab = placer.blockPrefabs[i];
                if (prefab == null) continue;
                Renderer renderer = prefab.GetComponent<Renderer>();
                if (renderer != null && renderer.sharedMaterial == instanceMat)
                    return prefab;
            }
        }

        return null;
    }

    public static Color PrefabColor(GameObject prefab)
    {
        Color empty = new Color(0.14f, 0.14f, 0.15f, 1f);
        if (prefab == null) return empty;

        Renderer renderer = prefab.GetComponent<Renderer>();
        if (renderer == null || renderer.sharedMaterial == null) return empty;

        Material mat = renderer.sharedMaterial;
        Color c;
        if (mat.HasProperty("_BaseColor"))
            c = mat.GetColor("_BaseColor");
        else if (mat.HasProperty("_Color"))
            c = mat.GetColor("_Color");
        else
            return empty;

        // Textured blocks use a white tint so URP shows the albedo as painted.
        // Inventory icons still need a readable swatch, so fall back to the
        // material's medieval earth / stone / oak identity.
        if (c.r > 0.98f && c.g > 0.98f && c.b > 0.98f)
        {
            if (mat.name == "Dirt" || mat.name == "Ground")
                c = new Color(0.49f, 0.31f, 0.17f, 1f);
            else if (mat.name == "Stone")
                c = new Color(0.45f, 0.47f, 0.49f, 1f);
            else if (mat.name == "Wood")
                c = new Color(0.54f, 0.35f, 0.19f, 1f);
        }

        c.a = 1f;
        return c;
    }

    public static string PrefabLabel(GameObject prefab)
    {
        if (prefab == null) return "";

        Renderer renderer = prefab.GetComponent<Renderer>();
        if (renderer != null && renderer.sharedMaterial != null && renderer.sharedMaterial.name.Length > 0)
            return renderer.sharedMaterial.name;

        string name = CleanName(prefab.name);
        const string suffix = "Block";
        if (name.EndsWith(suffix) && name.Length > suffix.Length)
            name = name.Substring(0, name.Length - suffix.Length);
        return name;
    }

    int MaxStack
    {
        get { return Mathf.Max(1, maxStackSize); }
    }

    void FillStarterStacks()
    {
        if (starterFilled) return;

        BlockPlacer placer = GetComponent<BlockPlacer>();
        if (placer == null)
            placer = FindFirstObjectByType<BlockPlacer>();
        if (placer == null || placer.blockPrefabs == null) return;

        int slot = 0;
        for (int i = 0; i < placer.blockPrefabs.Length && slot < HotbarSize; i++)
        {
            GameObject prefab = placer.blockPrefabs[i];
            if (prefab == null) continue;
            prefabs[slot] = prefab;
            counts[slot] = MaxStack;
            slot++;
        }

        starterFilled = slot > 0;
    }

    void LeftClick(int slot)
    {
        GameObject slotPrefab = GetPrefab(slot);
        int slotCount = GetCount(slot);

        if (!HasHeld)
        {
            if (slotPrefab == null) return;
            heldPrefab = slotPrefab;
            heldCount = slotCount;
            heldFromSlot = slot;
            ClearSlot(slot);
            return;
        }

        if (slotPrefab == null)
        {
            SetSlot(slot, heldPrefab, heldCount);
            ClearHeld();
            return;
        }

        if (slotPrefab == heldPrefab)
        {
            int space = MaxStack - slotCount;
            if (space <= 0) return;
            int move = Mathf.Min(space, heldCount);
            counts[slot] += move;
            heldCount -= move;
            if (heldCount <= 0) ClearHeld();
            return;
        }

        SetSlot(slot, heldPrefab, heldCount);
        heldPrefab = slotPrefab;
        heldCount = slotCount;
        heldFromSlot = slot;
    }

    void RightClick(int slot)
    {
        GameObject slotPrefab = GetPrefab(slot);
        int slotCount = GetCount(slot);

        if (!HasHeld)
        {
            if (slotPrefab == null) return;
            int take = (slotCount + 1) / 2;
            heldPrefab = slotPrefab;
            heldCount = take;
            heldFromSlot = slot;
            counts[slot] -= take;
            if (counts[slot] <= 0) ClearSlot(slot);
            return;
        }

        if (slotPrefab == null)
        {
            SetSlot(slot, heldPrefab, 1);
            heldCount--;
            if (heldCount <= 0) ClearHeld();
            return;
        }

        if (slotPrefab == heldPrefab)
        {
            if (slotCount >= MaxStack) return;
            counts[slot]++;
            heldCount--;
            if (heldCount <= 0) ClearHeld();
            return;
        }

        SetSlot(slot, heldPrefab, heldCount);
        heldPrefab = slotPrefab;
        heldCount = slotCount;
        heldFromSlot = slot;
    }

    int MergeIntoExisting(GameObject prefab, int left)
    {
        int max = MaxStack;
        for (int i = 0; i < TotalSlots && left > 0; i++)
        {
            if (prefabs[i] != prefab || counts[i] <= 0 || counts[i] >= max) continue;
            int move = Mathf.Min(max - counts[i], left);
            counts[i] += move;
            left -= move;
        }
        return left;
    }

    int FillEmptySlots(GameObject prefab, int left)
    {
        int max = MaxStack;
        for (int i = 0; i < TotalSlots && left > 0; i++)
        {
            if (prefabs[i] != null && counts[i] > 0) continue;
            int move = Mathf.Min(max, left);
            prefabs[i] = prefab;
            counts[i] = move;
            left -= move;
        }
        return left;
    }

    void DropHeldInWorld()
    {
        if (!HasHeld) return;
        DropStackInWorld(heldPrefab, heldCount);
    }

    void DropStackInWorld(GameObject prefab, int count)
    {
        if (prefab == null || count <= 0) return;

        PlayerCamera playerCamera = GetComponent<PlayerCamera>();
        if (playerCamera == null)
            playerCamera = FindFirstObjectByType<PlayerCamera>();
        Vector3 pos;
        if (playerCamera != null)
            pos = playerCamera.EyePosition + playerCamera.AimDirection * 1.5f;
        else
        {
            Transform dropFrom = Camera.main != null ? Camera.main.transform : transform;
            pos = dropFrom.position + dropFrom.forward * 1.5f;
        }
        for (int i = 0; i < count; i++)
            Instantiate(prefab, pos, Quaternion.identity);
    }

    void SetSlot(int slot, GameObject prefab, int count)
    {
        prefabs[slot] = prefab;
        counts[slot] = count;
        if (prefab == null || count <= 0)
            ClearSlot(slot);
    }

    void ClearSlot(int slot)
    {
        prefabs[slot] = null;
        counts[slot] = 0;
    }

    bool TryPlaceHeldInSlot(int slot)
    {
        if (!HasHeld || !ValidSlot(slot) || slot == OutputSlot) return false;
        if (GetPrefab(slot) != null) return false;

        SetSlot(slot, heldPrefab, heldCount);
        ClearHeld();
        return true;
    }

    void ClearHeld()
    {
        heldPrefab = null;
        heldCount = 0;
        heldFromSlot = -1;
    }

    void ReturnSlotToInventory(int slot)
    {
        if (!ValidSlot(slot)) return;

        GameObject prefab = GetPrefab(slot);
        int count = GetCount(slot);
        if (prefab == null || count <= 0)
        {
            ClearSlot(slot);
            return;
        }

        int left = TryAdd(prefab, count);
        if (left <= 0)
        {
            ClearSlot(slot);
            return;
        }

        counts[slot] = left;
        DropStackInWorld(prefab, left);
        ClearSlot(slot);
    }

    bool ValidSlot(int slot)
    {
        EnsureArrays();
        return slot >= 0 && slot < AllSlots;
    }

    void EnsureArrays()
    {
        if (prefabs == null || prefabs.Length != AllSlots)
            prefabs = ResizePrefabs(prefabs, AllSlots);
        if (counts == null || counts.Length != AllSlots)
            counts = ResizeCounts(counts, AllSlots);
    }

    static GameObject[] ResizePrefabs(GameObject[] source, int size)
    {
        GameObject[] next = new GameObject[size];
        if (source == null) return next;
        int copy = Mathf.Min(source.Length, size);
        for (int i = 0; i < copy; i++)
            next[i] = source[i];
        return next;
    }

    static int[] ResizeCounts(int[] source, int size)
    {
        int[] next = new int[size];
        if (source == null) return next;
        int copy = Mathf.Min(source.Length, size);
        for (int i = 0; i < copy; i++)
            next[i] = source[i];
        return next;
    }

    static string CleanName(string name)
    {
        if (string.IsNullOrEmpty(name)) return "";
        const string clone = "(Clone)";
        if (name.EndsWith(clone))
            name = name.Substring(0, name.Length - clone.Length);
        return name.Trim();
    }
}
