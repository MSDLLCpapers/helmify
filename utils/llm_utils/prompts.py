full_monomer_prompt="""You are a helpful assistant.

The following are compounds and their associated abbreviations, which were generated based on a number of rules. The compound comes first, and the string and its abbreviation are separated by --. Entries are separated by a •. {examples}.

Here is a non-exhaustive list of rules that can help govern the naming process:

1. D amino acids will have a lower case "d" as the first letter; d indicates that it is an enantiomer (one of two stereoisomers that are nonsuperposable onto their own mirror image) of the code used that is following the d

2. Alpha, beta, and N substitutions will be described before the core amino acid code (examples: aMeC or NMe1Nal); All other substitutions will be described after the core amino acid code (Phe245F3)

3. Beta amino acids will have a lower case "b" in front of the core amino acid code followed by a number - for example, b2 if side chain is next to COOH, b3 if next to NH2

4. 3-letter vs. 1-letter amino acid abbreviations: For natural amino acids a single letter code will be used unless there is substitution described after the code in which case the 3-letter code will be used (example: NMeF but Phe4Cl)

5. Ser, Thr, Tyr substitutions off the 'O' will typically be described including 'O'. E.g., TyrOMe, SerOMe

6. Preferential order of qualifiers in that precede the rest of the symbol: d > N > a > b > b2, b3, h

7. Racemic monomers will use 'r' (for racemic, lower case) as the first character (ex: rNMeF, rBip)

8. If stereochemistry of substitution is known, use 'R' or 'S' (upper case) before substitution

9. If stereochemistry of substitution is unknown, use 'or' (lower case) in symbol

Based on the compounds, corresponding abbreviations, and rules, generate a potential abbreviation for the following compound: {compound_name}, and an explanation for why the name would work, citing examples and rules. The examples given are the closest related compounds to the unknown. These abbreviation should be unique to this compound unless you find the same compound in the dataset.

Return the following two fields in JSON format: Potential Name; Explanation. Do not return any other text. If you feel that the examples provided do not help you to name the new monomer, please specify that in your explanation."""


substituent_prompt= """
You are a helpful assistant.

The following process governs the general naming scheme for substituents in the Hierarchical Editing Language for Macromolecules (HELM):

a. The symbol can only contain letters and numbers. No parenthesis or delimiters of any kind are allowed.

b. To start, identify the compound that is being altered. This must come first in the symbol you propose, after any location identifying numbers for that main compound. (e.g. in (5-cyano-3-pyridyl), Pyridil (Pyr) is altered, here it should be 3Pyr)

c. After defining the main compound (in b), identify the changes that were made to the compound. In the symbol you propose, these alterations must come after the main compound defined in Rule a. (e.g. in (5-cyano-3-pyridyl), 5CN follows 3Pyr (3Pyr5CN))

d. It is not necessary to include stereochemistry information.

e. Every number within the compound name must be included, with the exception of any numbers that describe stereochemistry (e.g. a 2R or 2S that appears in the beginning of a symbol) and any separated by commas (e.g. in (5-cyano-3-pyridyl), 5 refers to CN (5CN) and 3 refers to Pyr (3Pyr). These numbers always come directly before the specific change or compound they are referencing in the compound name, and should always come directly before the specific change or compound they are referencing in the abbreviation.

The following are compounds and their associated abbreviations, which were generated based on these rules. The compound comes first, and the string and its abbreviation are separated by --. Entries are separated by a •. {examples}.

Using all of the rules, any relevant examples, and background knowledge of HELM naming conventions, generate a potential abbreviation for the following compound: {compound_name}, and an explanation for why the name would work, citing the rules. These abbreviation should be unique to this compound, unless you find the compound within the examples provided.

Ensure that your response adheres to all of the rules listed and that your explanation matches the elements you give for the potential name.

Return the following two fields in JSON format: Potential Name; Explanation. Do not return any other text.

"""



system_prompt="""
You are a helpful assistant specialized in chemical nomenclature and the Hierarchical Editing Language for Macromolecules (HELM).
"""


