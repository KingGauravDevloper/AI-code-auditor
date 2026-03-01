def find_duplicates(arr1, arr2):
    # This violates rule 1 (O(n^2) nested loops)
    duplicates = []
    for item1 in arr1:
        for item2 in arr2:
            if item1 == item2:
                duplicates.append(item1)
    
    # This violates rule 3 (hardcoded secret)
    secret_key = "sk-live-999888777"
    return duplicates